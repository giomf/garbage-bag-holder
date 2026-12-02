# Run in FreeCAD: exec(open(".../holder.py").read())
import FreeCAD as App
import Part

# Parameters (mm)
ROLL_D = 45        # roll diameter
ROLL_L = 210       # roll width
CLEAR = 3          # radial clearance around the roll
WALL = 2.5         # tube wall / end cap thickness
BACK_H = 30        # glue plate height (centred on tube axis)
TAPE_W = 20        # recess for adhesive tape in the glue face
TAPE_D = 1
TAPE_END = 5       # closed margin at both ends so the recess is hidden
SLOT_W = 15        # dispensing slot width (bottom)
THUMB_W = 35       # thumb semicircle diameter (front wall, open end), must exceed SLOT_W
BLEND = 3         # radius where thumb notch runs into the slot
FILLET = 1.0       # edge rounding on slot/notch lips, must be < WALL/2
CHAMFER = 0.5      # bottom edge chamfer (closed end, sits on print bed)
SCREW_D = 4        # screw hole diameter
SCREW_HEAD = 8     # countersunk head diameter
SCREW_INSET = 25   # hole distance from each end

ri = ROLL_D / 2 + CLEAR
ro = ri + WALL
length = ROLL_L + 2 * CLEAR + WALL  # closed cap at x=0, open end at x=length
X = App.Vector(1, 0, 0)

tube = Part.makeCylinder(ro, length, App.Vector(0, 0, 0), X)
# flat back (y = -ro) is the glue surface
# plate sticks out TAPE_D further so the wall behind the tape recess stays WALL thick;
# it reaches the axis so it always joins the tube flush (cavity is cut out later)
back = Part.makeBox(length, ro + TAPE_D, BACK_H, App.Vector(0, -ro - TAPE_D, -BACK_H / 2)).cut(
    Part.makeBox(length - 2 * TAPE_END, TAPE_D, TAPE_W, App.Vector(TAPE_END, -ro - TAPE_D, -TAPE_W / 2)))
cavity = Part.makeCylinder(ri, length, App.Vector(WALL, 0, 0), X)
# Front cutout = dispensing slot + U-shaped thumb notch at the open end,
# drawn as one 2D outline (XZ plane) and pushed out through the front wall.
def rect(x0, x1, z0, z1):
    V = App.Vector
    return Part.Face(Part.makePolygon([V(x0, 0, z0), V(x1, 0, z0), V(x1, 0, z1), V(x0, 0, z1), V(x0, 0, z0)]))

# semicircle centred on the open end edge
fused = rect(WALL, length + 5, -SLOT_W / 2, SLOT_W / 2).fuse(
    Part.Face(Part.Wire(Part.makeCircle(THUMB_W / 2, App.Vector(length, 0, 0), App.Vector(0, 1, 0)))))
# 2D fuse leaves split faces; merge them into one outline
outline = Part.Face(Part.Wire(Part.__sortEdges__([e for e in fused.Edges if fused.ancestorsOfType(e, Part.Face).__len__() == 1])))
# grow + shrink rounds the inside corners where notch meets slot
outline = outline.makeOffset2D(BLEND, join=0).makeOffset2D(-BLEND, join=0)
# starts at the axis so it cuts the curved inner wall cleanly (no sliver)
front_cut = outline.extrude(App.Vector(0, ro + 1, 0))

shape = tube.fuse(back).cut(cavity).cut(front_cut).removeSplitter()

# round the slot + notch lips (front edges, not the closed end at x=0) and the
# open-end rim; must be one fillet call, rounding the rim afterwards fails in OCC
lips = [e for e in shape.Edges if e.BoundBox.YMin > ri / 2 and e.BoundBox.XMax > WALL + 0.1]
rim = [e for e in shape.Edges if e.BoundBox.XMin > length - 1e-6 and not any(e.isSame(l) for l in lips)]
shape = shape.makeFillet(FILLET, lips + rim)
# chamfer the edge that sits on the print bed (closed end) against elephant's foot
shape = shape.makeChamfer(CHAMFER, [e for e in shape.Edges if e.BoundBox.XMax < 1e-6])

# optional screw holes through the glue side, countersunk from inside;
# the screwdriver reaches them through the front slot
Y = App.Vector(0, 1, 0)
for x in (SCREW_INSET, length - SCREW_INSET):
    shape = shape.cut(Part.makeCylinder(SCREW_D / 2, ro + 2, App.Vector(x, -ro - 2, 0), Y))
    sink = (SCREW_HEAD - SCREW_D) / 2  # 90° countersink depth
    shape = shape.cut(Part.makeCone(SCREW_D / 2, SCREW_HEAD / 2 + 2, sink + 2, App.Vector(x, -ri - sink, 0), Y))

doc = App.ActiveDocument or App.newDocument("garbage_bag_holder")
for o in doc.Objects:
    doc.removeObject(o.Name)
obj = doc.addObject("Part::Feature", "Holder")
obj.Shape = shape
if obj.ViewObject:  # finer display mesh so curves don't look faceted
    obj.ViewObject.Deviation = 0.05
    obj.ViewObject.AngularDeflection = 5
doc.recompute()
assert shape.isValid() and len(shape.Solids) == 1
print("size:", shape.BoundBox.XLength, shape.BoundBox.YLength, shape.BoundBox.ZLength)

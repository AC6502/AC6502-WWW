"""A STEP file in which a shape used many times is stored once and placed many times.

  write(path, name, parts)   parts: [(label, shape, (r, g, b), [placement, ...])], each placement a gp_Trsf, a
                             build123d Location, or None for where the shape is; gzipped when path ends .stpZ

Each (shape, colour) is one product in the file, and each placement an instance of it, so a ribbon's 40 wires cost one
wire's geometry per colour, not 40. The colour is the product's: OpenCASCADE's STEP writer (the one build123d uses)
writes a colour on a product but not one on a single placement (tried on a component's label and on a SHUO, 2026-12-04),
and one shape is one product, so a shape placed in two colours is written as two copies.
"""
import contextlib, gzip, os, sys, tempfile


def _hush():
    """OpenCASCADE's messages above a failure, its transfer statistics among them, printed nowhere."""
    from OCP.Message import Message, Message_Gravity
    ps = Message.DefaultMessenger_s().Printers()
    for i in range(1, ps.Size() + 1):
        ps.Value(i).SetTraceLevel(Message_Gravity.Message_Fail)


@contextlib.contextmanager
def _quiet():
    """OpenCASCADE prints its statistics on the process's stdout: send them nowhere."""
    _hush()
    sys.stdout.flush()
    devnull = os.open(os.devnull, os.O_WRONLY)
    saved = os.dup(1)
    os.dup2(devnull, 1)
    try:
        yield
    finally:
        os.dup2(saved, 1)
        os.close(devnull)
        os.close(saved)


def write(path, name, parts):
    from OCP.TDocStd import TDocStd_Document
    from OCP.XCAFApp import XCAFApp_Application
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ColorSurf, XCAFDoc_ColorGen
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
    from OCP.TopLoc import TopLoc_Location
    from OCP.gp import gp_Trsf
    from OCP.STEPCAFControl import STEPCAFControl_Writer
    from OCP.STEPControl import STEPControl_AsIs
    from OCP.TDataStd import TDataStd_Name
    from OCP.Interface import Interface_Static
    doc = TDocStd_Document(TCollection_ExtendedString('XmlOcaf'))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    top = st.NewShape()
    TDataStd_Name.Set_s(top, TCollection_ExtendedString(name))
    seen = set()
    for label, shape, colour, places in parts:
        s = getattr(shape, 'wrapped', shape)
        if s.TShape() in seen:                         # one shape is one product: a second colour needs a copy
            from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
            s = BRepBuilderAPI_Copy(s).Shape().Located(s.Location())
        seen.add(s.TShape())
        # a shape's own location goes into its placements: a colour on a located shape isn't written
        loc = s.Location().Transformation()
        s = s.Located(TopLoc_Location())
        places = [(p if isinstance(p, gp_Trsf) else p.wrapped.Transformation()).Multiplied(loc) if p is not None else loc
                  for p in (places or [None])]
        proto = st.AddShape(s, False)
        TDataStd_Name.Set_s(proto, TCollection_ExtendedString(label))
        col = Quantity_Color(*colour, Quantity_TOC_RGB)
        ct.SetColor(proto, col, XCAFDoc_ColorGen)
        ct.SetColor(proto, col, XCAFDoc_ColorSurf)
        ex = TopExp_Explorer(s, TopAbs_SOLID)          # each solid too: what KiCad's 3D viewer reads
        while ex.More():
            sub = st.AddSubShape(proto, ex.Current())
            if not sub.IsNull():
                ct.SetColor(sub, col, XCAFDoc_ColorSurf)
            ex.Next()
        for p in places:
            st.AddComponent(top, proto, TopLoc_Location(p))
    st.UpdateAssemblies()
    Interface_Static.SetCVal_s('write.step.unit', 'MM')
    Interface_Static.SetIVal_s('write.surfacecurve.mode', 0)     # no curves in each face's parameters: a third the size
    w = STEPCAFControl_Writer()
    w.SetColorMode(True)
    w.SetNameMode(True)
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, 'm.step')
        with _quiet():
            w.Transfer(doc, STEPControl_AsIs)
            w.Write(f)
        data = open(f, 'rb').read()
    if path.endswith('.stpZ'):
        data = gzip.compress(data, mtime=0)
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)
    return len(data)


def move(x=0, y=0, z=0, rz=0, rx=0):
    """A placement: turned rx degrees about x, then rz degrees anticlockwise about z, then moved."""
    import math
    from OCP.gp import gp_Trsf, gp_Vec, gp_Ax1, gp_Pnt, gp_Dir
    t = gp_Trsf()
    if rx:
        r = gp_Trsf()
        r.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)), math.radians(rx))
        t = r
    if rz:
        r = gp_Trsf()
        r.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(rz))
        t = r.Multiplied(t)
    m = gp_Trsf()
    m.SetTranslation(gp_Vec(x, y, z))
    return m.Multiplied(t)


def wrap(src, dst, trsf):
    """A STEP file that holds src's model, its names and colours kept, placed by trsf: for a model KiCad's footprint
    offset can't turn the way it needs (a card standing upright)."""
    from OCP.TDocStd import TDocStd_Document
    from OCP.XCAFApp import XCAFApp_Application
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    from OCP.TopLoc import TopLoc_Location
    from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
    from OCP.STEPControl import STEPControl_AsIs
    from OCP.TDF import TDF_ChildIterator
    doc = TDocStd_Document(TCollection_ExtendedString('XmlOcaf'))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    r = STEPCAFControl_Reader()
    r.SetColorMode(True)
    r.SetNameMode(True)
    r.ReadFile(src)
    r.Transfer(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    free = []
    it = TDF_ChildIterator(st.BaseLabel(), False)
    while it.More():
        if st.IsFree_s(it.Value()) and st.IsShape_s(it.Value()):
            free.append(it.Value())
        it.Next()
    top = st.NewShape()
    for lab in free:
        st.AddComponent(top, lab, TopLoc_Location(trsf))
    st.UpdateAssemblies()
    w = STEPCAFControl_Writer()
    w.SetColorMode(True)
    w.SetNameMode(True)
    # only the new top: the old free shapes are written under it
    with _quiet():
        w.Transfer(top, STEPControl_AsIs)
        w.Write(dst)

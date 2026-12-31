import numpy as np;from mathutils.bvhtree import BVHTree;from mathutils import Vector
def opening(v,F,skin,ball,c,step=.0004):
    """visible eye opening seen from the front: corners, and upper/lower lid rim as functions of x"""
    bs=BVHTree.FromPolygons(v.tolist(),F[skin].tolist());bb=BVHTree.FromPolygons(v.tolist(),F[ball].tolist());d=Vector((0,1,0));R=[]
    def seen(x,z):
        h=bb.ray_cast(Vector((x,-.3,z)),d)
        if h[0] is None:return False
        k=bs.ray_cast(Vector((x,-.3,z)),d);return k[0] is None or k[0][1]>h[0][1]
    for x in np.arange(c[0]-.022,c[0]+.022,step):
        zs=[z for z in np.arange(c[2]-.012,c[2]+.012,step) if seen(x,z)]
        if zs:
            y=[bs.find_nearest(Vector((x,-.3+.3+c[1]-.012,z)))[0] for z in(max(zs)+step/2,min(zs)-step/2)];R.append((x,*y[0],*y[1]))
    return np.array(R)   # x, upper(xyz), lower(xyz)

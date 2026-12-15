"""Orthographic CAD previews from the saved STEP, with per-pixel depth testing."""
import numpy as np
from numba import njit
from PIL import Image
from scipy.ndimage import gaussian_filter

from audit_step import ROOT, load_parts
from export_fusion import classify, HARDWARE, SOFT


def color(name):
    _, kind = classify(name)
    if kind == SOFT:
        return (49, 69, 86)
    if 'idler' in name or name.startswith(('spool_', 'tool_', 'spread_bar')):
        return (246, 145, 48)
    if name.startswith(('housing_', 'servo_')) and name != 'housing_comb':
        return (57, 78, 94)
    if kind == HARDWARE:
        return (165, 179, 190)
    if name.startswith(('forearm_', 'palm_', 'wrist_', 'arm_base_')) or name.endswith(('carrier', 'yoke')):
        return (41, 133, 150)
    return (214, 228, 233)


@njit
def raster(vertices, faces, colors, depth, rgb):
    for i in range(len(faces)):
        a, b, c = faces[i]
        x, y, z = vertices[a]
        u, v, w = vertices[b]
        p, q, r = vertices[c]
        det = (u-x)*(q-y) - (v-y)*(p-x)
        if abs(det) < 1e-9:
            continue
        for j in range(max(0, int(min(y,v,q))), min(depth.shape[0], int(max(y,v,q))+1)):
            for k in range(max(0, int(min(x,u,p))), min(depth.shape[1], int(max(x,u,p))+1)):
                s = ((k-x)*(q-y) - (j-y)*(p-x))/det
                t = ((u-x)*(j-y) - (v-y)*(k-x))/det
                if min(s, t, 1-s-t) < -1e-7:
                    continue
                d = z + s*(w-z) + t*(r-z)
                if d > depth[j,k]:
                    depth[j,k] = d
                    rgb[j,k] = colors[i]


def preview(parts, path, azimuth, elevation, height):
    az, el = np.deg2rad([azimuth, elevation])
    view = np.array([np.cos(el)*np.cos(az), np.cos(el)*np.sin(az), np.sin(el)])
    right = np.array([-np.sin(az), np.cos(az), 0])
    basis = np.stack([right, np.cross(right, view), view])
    meshes = []
    for name, shape in parts:
        points, faces = shape.tessellate(0.08, 0.22)
        vertices = np.array([p.toTuple() for p in points]) @ basis.T
        meshes.append((vertices, np.asarray(faces), color(name)))
    lo = np.min([v.min(axis=0) for v, _, _ in meshes], axis=0)
    hi = np.max([v.max(axis=0) for v, _, _ in meshes], axis=0)
    scale = height * 2 * 0.91 / (hi[1]-lo[1])
    width = int((hi[0]-lo[0])*scale/2 + height*0.10)
    depth = np.full((height*2, width*2), -np.inf)
    rgb = np.full((*depth.shape, 3), 248, dtype=np.uint8)
    for vertices, faces, shade in meshes:
        v = (vertices - (lo+hi)/2)*scale + [width, height, 0]
        a, b, c = v[faces].transpose(1, 0, 2)
        normals = np.cross(b-a,c-a)
        normals /= np.linalg.norm(normals, axis=1)[:,None] + 1e-12
        normals[normals[:,2]<0] *= -1
        diffuse = np.maximum(0, normals @ [-0.43,-0.65,0.63])
        specular = np.maximum(0, normals @ [-0.23,-0.36,0.90])**24
        colors = (0.53 + 0.54*diffuse[:,None])*shade + 28*specular[:,None]
        raster(v, faces, colors.clip(0,255).astype(np.uint8), depth, rgb)
    # Screen-space shading brings out the slots, bores and recessed fasteners.
    mask = np.isfinite(depth)
    shade = np.ones(depth.shape, dtype=np.float32)
    for radius in (2, 7, 20):
        blur = gaussian_filter(np.where(mask, depth, 0).astype('f'), radius)
        weight = gaussian_filter(mask.astype('f'), radius)
        shade[mask] -= .14*np.clip((blur[mask]/weight[mask]-depth[mask])/radius, 0, 1)
    rgb = (rgb * shade[:,:,None]).astype(np.uint8)
    Image.fromarray(rgb).resize((width,height), Image.Resampling.LANCZOS).save(path)


def render_views(parts):
    hand = [(n, s) for n, s in parts if classify(n)[0][0] == '01_Hand']
    preview(hand, ROOT/'docs/img/hand_iso.png', -32, 12, 1000)
    preview(parts, ROOT/'docs/img/assembly_iso.png', -32, 10, 1500)


if __name__ == '__main__':
    render_views(load_parts(ROOT/'cad_out/robot_assembly.step'))

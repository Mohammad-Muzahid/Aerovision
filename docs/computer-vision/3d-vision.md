# 3D vision and spatial mapping

> Status: Phase 4 (v0.5.0) implements single-camera floor positions through the homography, fusion of the same
> Re-ID identity across cameras (mean of positions), trails, a density grid (`cv/spatial/floor.py`) and the
> 3D Spatial View (Three.js). Multi-view triangulation remains design only.

## Coordinate chain

```text
Image (u, v) pixels
   │  undistort, K⁻¹
Camera (Xc, Yc, Zc) metres, camera frame
   │  Rᵀ (Xc − t)
World (Xw, Yw, Zw) metres, terminal frame
   │  2D map transform (scale, rotation, offset)
Airport map (x, y) map units on the dashboard
```

## Single camera → floor position

Assume the person stands on the floor: map the bottom-centre of the box through $H^{-1}$. Fast and adequate
for density and flow; error grows with distance and occlusion of the feet.

## Multi-view triangulation

When cameras overlap, a point seen in two views with projection matrices $P_1, P_2$ is recovered by linear
triangulation (DLT): each view contributes two rows of $A X = 0$,

$$
A = \begin{bmatrix} u_1 p_1^{3T} - p_1^{1T} \\ v_1 p_1^{3T} - p_1^{2T} \\ u_2 p_2^{3T} - p_2^{1T} \\ v_2 p_2^{3T} - p_2^{2T} \end{bmatrix},
$$

solved by SVD, then refined by minimising reprojection error. Correspondence across views comes from Re-ID
plus the epipolar constraint $x_2^T F x_1 = 0$.

## Accuracy

Reported as position error in metres against synthetic ground truth, per method (homography vs triangulation)
and by distance from the camera.

## Visualisation

The 3D Spatial View (Phase 4) renders the terminal, camera frustums and positions with Three.js, using the same
world coordinates.

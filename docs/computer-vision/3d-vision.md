# 3D vision and spatial mapping

> Status: Phase 4 (v0.5.0) implements single-camera floor positions through the homography, trails, a density
> grid (`cv/spatial/floor.py`) and the 3D Spatial View (Three.js). Multi-view triangulation is built
> (`cv/multiview/geometry.py`): camera poses from the floor calibrations, DLT triangulation of heads, weighted
> fusion of foot positions. Epipolar matching and non-linear refinement are not built.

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

### As built

- **Poses without a checkerboard.** Each camera's floor homography inverted is $K[r_1\,r_2\,t]$ up to scale.
  With square pixels and the principal point at the image centre, $r_1 \perp r_2$ and $|r_1| = |r_2|$ give two
  equations linear in $1/f^2$, solved by least squares. A focal length outside a 15–130° field of view (for
  example a camera looking straight down, where the equations say nothing) falls back to an assumed 60°, and
  the dashboard says "assumed". $r_3 = r_1 \times r_2$, with its sign chosen so the camera is above the floor.
- **Sanity check for the operator.** The recovered camera position gives an estimated mount height, shown under
  each calibrated camera on 3D Spatial View. A height far from reality means the calibration points are off.
- **What is triangulated.** The head (top centre of the box) of a person with the same Re-ID identity in 2+
  calibrated cameras. Accepted only with reprojection error ≤ 4 % of the image height and a height of
  0.8–2.3 m. Correspondence is Re-ID only; the epipolar constraint is not used yet.
- **Floor position.** Foot estimates weighted by $1/\text{error}^2$ of each calibration (error floored at
  5 cm). A camera whose box touches the bottom edge (feet hidden) gives no foot estimate when another camera
  sees the feet. The triangulated head position is used when no camera sees the feet or the foot estimates
  disagree by more than 1.5 m. Each person carries `method`: `single`, `fused` or `triangulated`.
- **Tested** on synthetic cameras with known poses (`tests/cv/test_multiview.py`): exact data recovers the
  focal length, camera position and a 1.75 m head to 1 mm; with 2-pixel click noise the height stays within
  15 cm. No real multi-camera footage with ground truth has been measured.

## Accuracy

Reported as position error in metres against synthetic ground truth, per method (homography vs triangulation)
and by distance from the camera.

## Visualisation

The 3D Spatial View (Phase 4) renders the terminal, camera frustums and positions with Three.js, using the same
world coordinates.

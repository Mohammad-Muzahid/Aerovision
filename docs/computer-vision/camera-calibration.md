# Camera calibration

> Status: Phase 4 (v0.5.0) implements the ground-plane homography below (`cv/calibration/homography.py`):
> four or more clicked point pairs, image to floor, with the mean error reported. Intrinsics, distortion and
> extrinsics remain design only.

## Intrinsics

The pinhole model maps a point in camera coordinates $(X_c, Y_c, Z_c)$ to pixels $(u, v)$:

$$
s \begin{bmatrix} u \\ v \\ 1 \end{bmatrix} =
\underbrace{\begin{bmatrix} f_x & 0 & c_x \\ 0 & f_y & c_y \\ 0 & 0 & 1 \end{bmatrix}}_{K}
\begin{bmatrix} X_c \\ Y_c \\ Z_c \end{bmatrix}
$$

Lens distortion (radial $k_1, k_2, k_3$, tangential $p_1, p_2$) is estimated with $K$ from images of a
checkerboard (Zhang's method, `cv2.calibrateCamera`). Quality check: reprojection error, target < 0.5 px.

## Extrinsics

Rotation $R$ and translation $t$ place the camera in the world:
$X_c = R\,X_w + t$, so the full projection is $s\,\tilde{x} = K\,[R \mid t]\,\tilde{X}_w$.
Estimated from known floor points with `cv2.solvePnP`.

## Ground-plane homography

For points on the floor ($Z_w = 0$) the projection reduces to a 3×3 homography $H$:

$$
s \begin{bmatrix} u \\ v \\ 1 \end{bmatrix} = K \begin{bmatrix} r_1 & r_2 & t \end{bmatrix}
\begin{bmatrix} X_w \\ Y_w \\ 1 \end{bmatrix} = H \begin{bmatrix} X_w \\ Y_w \\ 1 \end{bmatrix}
$$

$H$ can also be estimated directly from ≥ 4 image–floor correspondences (`cv2.findHomography`, RANSAC). A
person's position is the bottom-centre of their box mapped through $H^{-1}$.

## In simulation

Synthetic cameras have known $K$, $R$, $t$, so calibration accuracy is measured against ground truth.

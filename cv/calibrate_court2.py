import json
import math
import os
import cv2
import numpy as np

# standard Tennis Court Dimensions (in meters)
# origin (0, 0, 0) is the center of the net on the court floor (Y = 0)
# +Z is the near half (server side, baseline at +11.885m)
# -Z is the far half (receiver side, baseline at -11.885m)
SINGLES_HALF_W = 4.115     # 8.23m total singles width
DOUBLES_HALF_W = 5.485     # 10.97m total doubles width
SERVICE_LINE_Z = 6.40      # 6.40m from net to service line
BASELINE_Z = 11.885        # 11.885m from net to baseline
NET_HEIGHT_CENTER = 0.914  # 0.914m (3 ft) at center
NET_HEIGHT_POST = 1.07     # 1.07m (3.5 ft) at doubles posts

#all of the above data was provided by Gemini

CALIB_POINTS_SPEC = [
    ("1: Near Baseline + Left Singles Line",    [-SINGLES_HALF_W,  BASELINE_Z]),
    ("2: Near Baseline + Right Singles Line",   [ SINGLES_HALF_W,  BASELINE_Z]),
    ("3: Net Ground Line + Left Singles Line",  [-SINGLES_HALF_W,  0.0]),
    ("4: Net Ground Line + Right Singles Line", [ SINGLES_HALF_W,  0.0]),
    ("5: Far Service Line + Left Singles Line", [-SINGLES_HALF_W, -SERVICE_LINE_Z]),
    ("6: Far Service Line + Right Singles Line",[ SINGLES_HALF_W, -SERVICE_LINE_Z]),
    ("7: Far Baseline + Left Singles Line",     [-SINGLES_HALF_W, -BASELINE_Z]),
    ("8: Far Baseline + Right Singles Line",    [ SINGLES_HALF_W, -BASELINE_Z]),
]

CALIB_COURT_PTS_M = np.array([pt for _, pt in CALIB_POINTS_SPEC], dtype=np.float32)

# All ground court lines in (X, Z) meters for OpenGL & 2D video projection
COURT_LINES_M = [
    # Near & Far Baselines (Doubles width)
    [(-DOUBLES_HALF_W,  BASELINE_Z), ( DOUBLES_HALF_W,  BASELINE_Z)],
    [(-DOUBLES_HALF_W, -BASELINE_Z), ( DOUBLES_HALF_W, -BASELINE_Z)],
    # Doubles Sidelines
    [(-DOUBLES_HALF_W, -BASELINE_Z), (-DOUBLES_HALF_W,  BASELINE_Z)],
    [( DOUBLES_HALF_W, -BASELINE_Z), ( DOUBLES_HALF_W,  BASELINE_Z)],
    # Singles Sidelines
    [(-SINGLES_HALF_W, -BASELINE_Z), (-SINGLES_HALF_W,  BASELINE_Z)],
    [( SINGLES_HALF_W, -BASELINE_Z), ( SINGLES_HALF_W,  BASELINE_Z)],
    # Near & Far Service Lines
    [(-SINGLES_HALF_W,  SERVICE_LINE_Z), ( SINGLES_HALF_W,  SERVICE_LINE_Z)],
    [(-SINGLES_HALF_W, -SERVICE_LINE_Z), ( SINGLES_HALF_W, -SERVICE_LINE_Z)],
    # Center Service Line & Baseline Center Marks
    [(0.0, -SERVICE_LINE_Z), (0.0, SERVICE_LINE_Z)],
    [(0.0,  BASELINE_Z - 0.15), (0.0,  BASELINE_Z)],
    [(0.0, -BASELINE_Z + 0.15), (0.0, -BASELINE_Z)],
    # Net Ground Line (Z = 0)
    [(-DOUBLES_HALF_W, 0.0), (DOUBLES_HALF_W, 0.0)],
]

# Skeleton bone pairs for OpenGL rendering
BONES = [
    ("left_shoulder", "right_shoulder"),
    ("left_shoulder", "left_hip"), ("right_shoulder", "right_hip"),
    ("left_hip", "right_hip"),
    ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"),
    ("right_shoulder", "right_elbow"), ("right_elbow", "right_wrist"),
    ("left_hip", "left_knee"), ("left_knee", "left_ankle"),
    ("right_hip", "right_knee"), ("right_knee", "right_ankle"),
    ("neck", "head_center"),
]

# Anatomical bone lengths (meters) for 2D -> 3D Z-depth foreshortening
BONE_LENGTHS_M = {
    ("left_shoulder", "left_elbow"): 0.30, ("left_elbow", "left_wrist"): 0.26,
    ("right_shoulder", "right_elbow"): 0.30, ("right_elbow", "right_wrist"): 0.26,
    ("left_hip", "left_knee"): 0.43, ("left_knee", "left_ankle"): 0.42,
    ("right_hip", "right_knee"): 0.43, ("right_knee", "right_ankle"): 0.42,
}


def click_court_keypoints(frame):
    """Interactive 8-point full-court calibration on frame 0."""
    clicked = []
    total_pts = len(CALIB_POINTS_SPEC)

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(clicked) < total_pts:
            clicked.append([float(x), float(y)])

    win_name = "Full-Court Calibration (Click 8 Points | 'u'=Undo, 'r'=Reset, 'Enter'=Confirm)"
    cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(win_name, on_mouse)

    while True:
        disp = frame.copy()
        if len(clicked) < total_pts:
            prompt = f"Click Point {CALIB_POINTS_SPEC[len(clicked)][0]}  ({len(clicked)}/{total_pts})"
            banner_color = (0, 255, 255)
        else:
            prompt = "All 8 points set! Press ENTER to continue (or 'u' to undo)"
            banner_color = (0, 255, 0)

        cv2.rectangle(disp, (10, 10), (760, 52), (20, 20, 20), -1)
        cv2.putText(disp, prompt, (20, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.68, banner_color, 2)

        for idx, pt in enumerate(clicked):
            cx, cy = int(pt[0]), int(pt[1])
            cv2.circle(disp, (cx, cy), 6, (0, 0, 255), -1)
            cv2.putText(disp, str(idx + 1), (cx + 8, cy - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 255), 2)
            if idx % 2 == 1:
                prev_pt = clicked[idx - 1]
                cv2.line(disp, (int(prev_pt[0]), int(prev_pt[1])), (cx, cy), (0, 255, 0), 2)

        cv2.imshow(win_name, disp)
        key = cv2.waitKey(20) & 0xFF
        if key == ord("u") and clicked:
            clicked.pop()
        elif key == ord("r"):
            clicked.clear()
        elif key in (13, 32) and len(clicked) == total_pts:
            break

    cv2.destroyWindow(win_name)
    return np.array(clicked, dtype=np.float32)


def draw_projected_court(frame, H_court_to_px):
    """Projects all 3D ITF court lines onto the video frame."""
    overlay = frame.copy()
    for (x1, z1), (x2, z2) in COURT_LINES_M:
        pts_m = np.array([[[x1, z1], [x2, z2]]], dtype=np.float32)
        pts_px = cv2.perspectiveTransform(pts_m, H_court_to_px)[0]
        p1 = (int(round(pts_px[0][0])), int(round(pts_px[0][1])))
        p2 = (int(round(pts_px[1][0])), int(round(pts_px[1][1])))

        if z1 == 0.0 and z2 == 0.0:
            color = (255, 255, 0)   # net ground line
        elif abs(z1) == BASELINE_Z and abs(z2) == BASELINE_Z:
            color = (0, 215, 255)   # baselines
        else:
            color = (0, 255, 0)     # sidelines and service Lines

        cv2.line(overlay, p1, p2, color, 2, cv2.LINE_AA)

    srv_px = cv2.perspectiveTransform(
        np.array([[[0.0, BASELINE_Z]]], dtype=np.float32), H_court_to_px
    )[0][0]
    cv2.circle(overlay, (int(round(srv_px[0])), int(round(srv_px[1]))), 7, (255, 0, 255), -1)
    return cv2.addWeighted(overlay, 0.78, frame, 0.22, 0)


def lift_player_to_court_3d(
    pts_2d,
    scale_m_per_px,
    anchor_3d=(0.0, 0.0, BASELINE_Z),
    ref_ankle_px=None,
):
    """
    Lifts 2D player pixel keypoints into 3D OpenGL court coordinates (meters, Y-up)
    relative to the center of the court `(0, 0, 0)` on the floor at the net.
    If `ref_ankle_px` = (ref_x, ref_ground_y) is provided, `anchor_3d` corresponds to
    that planted court-floor reference so X tracks true lateral court position (and
    jumping lifts the feet off Y = 0) instead of re-centering the feet to X = 0 each frame.
    """
    if pts_2d is None:
        return None

    ax, ay, az = anchor_3d
    if ref_ankle_px is not None:
        origin_x, ground_y = ref_ankle_px
    else:
        origin_x = 0.5 * (pts_2d["left_ankle"][0] + pts_2d["right_ankle"][0])
        ground_y = max(pts_2d["left_ankle"][1], pts_2d["right_ankle"][1])

    pts_3d = {}
    for name, (px, py) in pts_2d.items():
        if px <= 0 and py <= 0:
            pts_3d[name] = np.array([ax, ay, az], dtype=float)
            continue
        x_gl = ax + (px - origin_x) * scale_m_per_px
        y_gl = ay + max(0.0, (ground_y - py) * scale_m_per_px)
        pts_3d[name] = np.array([x_gl, y_gl, az], dtype=float)


    pts_3d["left_shoulder"][2] = az - 0.08
    pts_3d["right_shoulder"][2] = az + 0.08
    pts_3d["left_hip"][2] = az - 0.06
    pts_3d["right_hip"][2] = az + 0.06

    for (parent, child), target_len in BONE_LENGTHS_M.items():
        p_pos = pts_3d[parent]
        c_pos = pts_3d[child]
        dx = c_pos[0] - p_pos[0]
        dy = c_pos[1] - p_pos[1]
        dz = math.sqrt(max(0.0, target_len * target_len - (dx * dx + dy * dy)))


        sign = -1.0 if "wrist" in child or "elbow" in child else 1.0
        pts_3d[child][2] = p_pos[2] + sign * dz * 0.55

    pts_3d["neck"] = 0.5 * (pts_3d["left_shoulder"] + pts_3d["right_shoulder"])
    pts_3d["head_center"] = 0.5 * (pts_3d["left_ear"] + pts_3d["right_ear"])

    return {k: [round(float(c), 4) for c in v] for k, v in pts_3d.items()}

def find_contact_and_bounce_frames(frames):
    """
    Finds:
      1. `contact_idx`: Actual racket strike AFTER the toss apex (detected via sharp downward
         ball acceleration spike or peak reaching height of the server's hitting wrist).
      2. `bounce_idx`: Sharp downward-to-upward reversal after contact (local max pixel Y),
         falling back to the lowest real ball detection after contact.
    """
    ball_pts = [
        (i, f["ball_2d"]["center"][0], f["ball_2d"]["center"][1], bool(f["ball_2d"].get("interpolated", False)))
        for i, f in enumerate(frames)
        if f["ball_2d"] is not None
    ]
    if len(ball_pts) < 6:
        return None, None

    # 1. Find the toss apex (highest point of ball in image = minimum pixel Y)
    apex_pos = int(np.argmin([y for _, _, y, _ in ball_pts]))
    apex_idx = ball_pts[apex_pos][0]
    last_ball_idx = ball_pts[-1][0]

    # 2. Find server's hitting wrist peak (min pixel Y) after the toss apex
    wrist_peak_idx = None
    best_wrist_y = 1e9
    for i in range(apex_idx, last_ball_idx + 1):
        kps = frames[i].get("player_keypoints_2d")
        if not kps:
            continue
        rw = kps.get("right_wrist")
        if rw and rw[0] > 0 and rw[1] > 0 and rw[1] < best_wrist_y:
            best_wrist_y = rw[1]
            wrist_peak_idx = i

    # 3. Look for a sudden downward acceleration spike (racket strike) after toss apex
    spike_idx = None
    best_spike = 0.0
    spike_hi = min(last_ball_idx - 2, wrist_peak_idx + 15) if wrist_peak_idx is not None else last_ball_idx - 2

    for k in range(apex_pos + 2, len(ball_pts) - 2):
        idx_curr = ball_pts[k][0]
        if idx_curr > spike_hi:
            break
        # Skip interpolated gaps where velocity is artificially constant
        if ball_pts[k][3] or ball_pts[k - 1][3] or ball_pts[k + 1][3]:
            continue

        dt_prev = max(1, ball_pts[k][0] - ball_pts[k - 2][0])
        dt_next = max(1, ball_pts[k + 2][0] - ball_pts[k][0])
        vy_before = (ball_pts[k][2] - ball_pts[k - 2][2]) / float(dt_prev)
        vy_after = (ball_pts[k + 2][2] - ball_pts[k][2]) / float(dt_next)
        accel = vy_after - vy_before

        if vy_after > max(12.0, 2.2 * max(vy_before, 1.0)) and accel > 10.0 and accel > best_spike:
            best_spike = accel
            spike_idx = idx_curr

    if spike_idx is not None:
        contact_idx = spike_idx
    elif wrist_peak_idx is not None and apex_idx < wrist_peak_idx < last_ball_idx:
        contact_idx = wrist_peak_idx
    else:
        contact_idx = apex_idx

    # 4. Find bounce strictly after contact (prefer non-interpolated detections)
    post_contact_real = [(i, y) for i, _, y, interp in ball_pts if i > contact_idx and not interp]
    post_contact = post_contact_real if len(post_contact_real) >= 3 else [(i, y) for i, _, y, _ in ball_pts if i > contact_idx]

    bounce_idx = None
    for k in range(2, len(post_contact) - 1):
        _, y_prev = post_contact[k - 1]
        idx_curr, y_curr = post_contact[k]
        _, y_next = post_contact[k + 1]

        if y_curr >= y_prev and y_curr > y_next and (y_curr - y_next) > 3.0:
            bounce_idx = idx_curr
            break

    if bounce_idx is None and post_contact:
        bounce_idx = max(post_contact, key=lambda item: item[1])[0]

    return contact_idx, bounce_idx


def reconstruct_3d_ball_arc(frames, fps, contact_idx, bounce_idx, bounce_3d):
    """
    Populates `ball_3d` = [X, Y, Z] in meters for every frame:
      - Pre-toss: None (ball remains in server's left hand).
      - Toss -> Contact: physical gravity parabola rising from left_wrist to racket contact `p0`.
      - Contact -> Bounce: exact 3D projectile parabola connecting racket strike to `bounce_3d`.
      - Post-bounce: physical rebound trajectory using coefficient of restitution e = 0.72.
    """
    if contact_idx is None or bounce_idx is None or bounce_3d is None or bounce_idx <= contact_idx:
        return

    g = 9.81
    t0 = contact_idx / fps
    t1 = bounce_idx / fps
    dt_flight = max(0.05, t1 - t0)
    if dt_flight > 0.85:
        print(f"[Warn] Flight time dt={dt_flight:.2f}s looks long for a serve (if video is slow-mo, pass real capture fps).")

    # Start point at racket contact: directly above server's contact position in court coordinates
    contact_joints = frames[contact_idx].get("player_joints_3d")
    if contact_joints and "right_wrist" in contact_joints:
        rw = contact_joints["right_wrist"]
        p0 = np.array([rw[0], max(2.35, rw[1] + 0.45), rw[2] - 0.35], dtype=float)
    else:
        p0 = np.array([0.0, 2.65, BASELINE_Z - 0.35], dtype=float)

    p1 = np.array(bounce_3d, dtype=float)  # [X_bounce, 0.0, Z_bounce]

    # Solve exact initial velocity (vx, vy0, vz) to hit p1 at t1 under gravity
    vx = (p1[0] - p0[0]) / dt_flight
    vz = (p1[2] - p0[2]) / dt_flight
    vy0 = (p1[1] - p0[1] + 0.5 * g * dt_flight * dt_flight) / dt_flight

    # Impact velocity just before bounce for post-bounce rebound
    vy_impact = vy0 - g * dt_flight
    vy_rebound = -0.72 * vy_impact

    # Find toss start by walking backward from the toss apex while the ball was rising
    pre_contact = [
        (i, frames[i]["ball_2d"]["center"][1])
        for i in range(0, contact_idx + 1)
        if frames[i]["ball_2d"] is not None
    ]
    if pre_contact:
        apex_k = int(np.argmin([y for _, y in pre_contact]))
        k = apex_k
        while k > 0 and pre_contact[k - 1][1] >= pre_contact[k][1] - 2.0:
            k -= 1
        toss_start_idx = pre_contact[k][0]
    else:
        toss_start_idx = max(0, contact_idx - int(0.8 * fps))

    # Solve physical gravity parabola for the toss from left_wrist at toss_start_idx to p0 at contact_idx
    t_toss0 = toss_start_idx / fps
    dt_toss = max(0.05, t0 - t_toss0)
    toss_joints = frames[toss_start_idx].get("player_joints_3d")
    if toss_joints and "left_wrist" in toss_joints:
        p_toss0 = np.array(toss_joints["left_wrist"], dtype=float)
    else:
        p_toss0 = np.array([p0[0], 1.15, BASELINE_Z - 0.15], dtype=float)

    vx_toss = (p0[0] - p_toss0[0]) / dt_toss
    vz_toss = (p0[2] - p_toss0[2]) / dt_toss
    vy_toss0 = (p0[1] - p_toss0[1] + 0.5 * g * dt_toss * dt_toss) / dt_toss

    for i, f in enumerate(frames):
        t = i / fps
        if toss_start_idx <= i < contact_idx:
            tau = t - t_toss0
            tx = p_toss0[0] + vx_toss * tau
            ty = max(0.0, p_toss0[1] + vy_toss0 * tau - 0.5 * g * tau * tau)
            tz = p_toss0[2] + vz_toss * tau
            f["ball_3d"] = [round(float(tx), 4), round(float(ty), 4), round(float(tz), 4)]
            f["ball_phase"] = "toss"

        elif contact_idx <= i <= bounce_idx:
            tau = t - t0
            bx = p0[0] + vx * tau
            by = max(0.0, p0[1] + vy0 * tau - 0.5 * g * tau * tau)
            bz = p0[2] + vz * tau
            f["ball_3d"] = [round(float(bx), 4), round(float(by), 4), round(float(bz), 4)]
            f["ball_phase"] = "flight"

        elif bounce_idx < i <= bounce_idx + int(0.6 * fps):
            tau_reb = t - t1
            bx = p1[0] + 0.85 * vx * tau_reb
            by = max(0.0, vy_rebound * tau_reb - 0.5 * g * tau_reb * tau_reb)
            bz = p1[2] + 0.85 * vz * tau_reb
            f["ball_3d"] = [round(float(bx), 4), round(float(by), 4), round(float(bz), 4)]
            f["ball_phase"] = "rebound"
        else:
            f["ball_3d"] = None
            f["ball_phase"] = None


def calibrate_and_export(
    video_path="cv/Videos/tennis4.mp4",
    tracking_json="cv/results/tennis4_tracking.json",
    output_video="cv/results/tennis4_court_overlay.mp4",
    output_opengl_json="cv/results/tennis4_opengl.json",
):
    with open(tracking_json, "r") as f:
        data = json.load(f)
    frames = data["frames"]
    fps = float(data["fps"])

    cap = cv2.VideoCapture(video_path)
    ret, first_frame = cap.read()
    if not ret:
        raise RuntimeError(f"Cannot read {video_path}")

    # 1. Click 8 points across Near Baseline, Net, Far Service Line, and Far Baseline
    clicked_px = click_court_keypoints(first_frame)
    H_court_to_px, _ = cv2.findHomography(CALIB_COURT_PTS_M, clicked_px, method=0)
    H_px_to_court = np.linalg.inv(H_court_to_px)

    reproj_px = cv2.perspectiveTransform(CALIB_COURT_PTS_M.reshape(-1, 1, 2), H_court_to_px).reshape(-1, 2)
    mean_err_px = float(np.mean(np.linalg.norm(reproj_px - clicked_px, axis=1)))
    print(f"[Calibration] 8-point homography computed (mean reprojection error: {mean_err_px:.2f} px)")

    # 2. Compute Player Pixel-to-Meter Scale & Court-Centered Anchor, Then Lift Skeleton to 3D
    px_heights = []
    ankle_xs = []
    ankle_ys = []
    for f_data in frames:
        kps = f_data.get("player_keypoints_2d")
        if kps and kps["nose"][1] > 0 and kps["left_ankle"][1] > 0 and kps["right_ankle"][1] > 0:
            ax_px = 0.5 * (kps["left_ankle"][0] + kps["right_ankle"][0])
            ay_px = max(kps["left_ankle"][1], kps["right_ankle"][1])
            ankle_xs.append(ax_px)
            ankle_ys.append(ay_px)
            px_heights.append((ay_px - kps["nose"][1]) * 1.14)

    ref_px_height = float(np.percentile(px_heights, 85)) if px_heights else 300.0
    scale_m_per_px = 1.78 / ref_px_height

    # Project the player's planted foot position through H_px_to_court so X & Z are in court-center meters
    if ankle_xs and ankle_ys:
        init_n = max(1, min(15, len(ankle_xs)))
        ref_ankle_x = float(np.median(ankle_xs[:init_n]))
        ref_ground_y = float(np.percentile(ankle_ys, 85))
        foot_px = np.array([[[ref_ankle_x, ref_ground_y]]], dtype=np.float32)
        server_x_m, server_z_m = cv2.perspectiveTransform(foot_px, H_px_to_court)[0][0]
        server_x_m = float(np.clip(server_x_m, -DOUBLES_HALF_W - 2.0, DOUBLES_HALF_W + 2.0))
        server_z_m = float(np.clip(server_z_m, BASELINE_Z - 2.5, BASELINE_Z + 3.0))
        server_anchor_3d = (server_x_m, 0.0, server_z_m)
        ref_ankle_px = (ref_ankle_x, ref_ground_y)
        print(f"[Server Anchor] Court-centered feet at (X={server_x_m:.2f}m, Y=0.00m, Z={server_z_m:.2f}m)")
    else:
        server_anchor_3d = (0.0, 0.0, BASELINE_Z)
        ref_ankle_px = None

    for f_data in frames:
        f_data["player_joints_3d"] = lift_player_to_court_3d(
            f_data.get("player_keypoints_2d"),
            scale_m_per_px,
            anchor_3d=server_anchor_3d,
            ref_ankle_px=ref_ankle_px,
        )

    # 3. Detect Contact & Bounce Frames, Map Bounce to Court Meters, and Reconstruct 3D Ball Arc
    contact_idx, bounce_idx = find_contact_and_bounce_frames(frames)
    bounce_info = None

    if bounce_idx is not None:
        bx_px, by_px = frames[bounce_idx]["ball_2d"]["center"]
        pt_px = np.array([[[bx_px, by_px]]], dtype=np.float32)
        bx_m, bz_m = cv2.perspectiveTransform(pt_px, H_px_to_court)[0][0]

        # Check if serve landed IN the far singles service box (Z in [-6.40, 0], |X| <= 4.115)
        is_in = bool((-SERVICE_LINE_Z <= bz_m <= 0.0) and (abs(bx_m) <= SINGLES_HALF_W))
        bounce_info = {
            "frame": int(bounce_idx),
            "time": round(float(bounce_idx / fps), 4),
            "pixel": [round(float(bx_px), 1), round(float(by_px), 1)],
            "court_3d": [round(float(bx_m), 3), 0.0, round(float(bz_m), 3)],
            "in_bounds": is_in,
        }
        print(f"[Contact] Frame #{contact_idx} | [Bounce] Frame #{bounce_idx} -> Court (X={bx_m:.2f}m, Z={bz_m:.2f}m) | {'IN' if is_in else 'OUT'}")

        reconstruct_3d_ball_arc(frames, fps, contact_idx, bounce_idx, bounce_info["court_3d"])

    # 4. Render Video with Projected Court Grid & Bounce Marker
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    writer = cv2.VideoWriter(output_video, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))

    for i, f_data in enumerate(frames):
        ret, frame = cap.read()
        if not ret:
            break

        vis = draw_projected_court(frame, H_court_to_px)
        vis = draw_player_skeleton(vis, f_data.get("player_keypoints_2d"))


        if f_data["ball_2d"] is not None:
            cx, cy = int(f_data["ball_2d"]["center"][0]), int(f_data["ball_2d"]["center"][1])
            cv2.circle(vis, (cx, cy), 8, (0, 255, 255), -1)

        if bounce_info is not None and i >= bounce_info["frame"]:
            bx, by = int(bounce_info["pixel"][0]), int(bounce_info["pixel"][1])
            ring_color = (0, 255, 0) if bounce_info["in_bounds"] else (0, 0, 255)
            label = "IN" if bounce_info["in_bounds"] else "OUT"
            cv2.circle(vis, (bx, by), 14, ring_color, 3)
            cv2.putText(vis, f"BOUNCE ({label})", (bx + 16, by + 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, ring_color, 2)

        writer.write(vis)

    cap.release()
    writer.release()

    # 5. Export Complete 3D OpenGL Scene JSON
    opengl_payload = {
        "video": video_path,
        "fps": round(fps, 2),
        "total_frames": len(frames),
        "contact_frame": int(contact_idx) if contact_idx is not None else None,
        "court_3d": {
            "singles_half_width": SINGLES_HALF_W,
            "doubles_half_width": DOUBLES_HALF_W,
            "service_line_z": SERVICE_LINE_Z,
            "baseline_z": BASELINE_Z,
            "net_height_center": NET_HEIGHT_CENTER,
            "net_height_post": NET_HEIGHT_POST,
            "server_spawn_3d": [round(float(c), 3) for c in server_anchor_3d],
            "lines_xz": COURT_LINES_M,
        },
        "skeleton_bones": BONES,
        "bounce": bounce_info,
        "frames": frames,
    }

    with open(output_opengl_json, "w") as f:
        json.dump(opengl_payload, f, indent=2)

    print(f"[OK] Saved full-court overlay video -> {output_video}")
    print(f"[OK] Saved ready-to-render 3D OpenGL JSON -> {output_opengl_json}")

def draw_player_skeleton(frame, pts_2d):
    """Draws the 2D player skeleton bones and keypoints onto the video frame."""
    if not pts_2d:
        return frame

    vis = frame.copy()
    # Draw bones (excluding synthetic neck/head_center which aren't in 2D keypoints)
    for joint_a, joint_b in BONES[:-1]:
        pt_a = pts_2d.get(joint_a)
        pt_b = pts_2d.get(joint_b)
        if pt_a and pt_b and pt_a[0] > 0 and pt_b[0] > 0:
            p1 = (int(round(pt_a[0])), int(round(pt_a[1])))
            p2 = (int(round(pt_b[0])), int(round(pt_b[1])))
            cv2.line(vis, p1, p2, (255, 200, 0), 2, cv2.LINE_AA)

    # Draw joint dots
    for name, pt in pts_2d.items():
        if pt and pt[0] > 0 and pt[1] > 0:
            cx, cy = int(round(pt[0])), int(round(pt[1]))
            cv2.circle(vis, (cx, cy), 4, (0, 255, 128), -1, cv2.LINE_AA)

    return vis



if __name__ == "__main__":
    calibrate_and_export()

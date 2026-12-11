import json
import os
import cv2
import numpy as np
from ultralytics import YOLO

# COCO 17 keypoint names & skeleton connections
KP_NAMES = [
    "nose", "left_eye", "right_eye", "left_ear", "right_ear",
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip",
    "left_knee", "right_knee", "left_ankle", "right_ankle",
]

SKELETON_EDGES = [
    (5, 6), (5, 11), (6, 12), (11, 12),        # Torso
    (5, 7), (7, 9), (6, 8), (8, 10),           # Arms
    (11, 13), (13, 15), (12, 14), (14, 16),    # Legs
]


def filter_and_interpolate_ball(
    raw_candidates_per_frame,
    frame_width,
    frame_height=1080,
    player_kps_list=None,
    max_speed_px_per_frame=95.0,
    min_cluster_neighbors=2,
    max_interp_gap=10,
):
    """
    Filters out stationary background false positives & stray jumps, then interpolates short gaps:
      1. Associates detections into multi-frame tracks using a velocity-gated nearest-neighbor tracker.
      2. Rejects stationary tracks (e.g. stray balls sitting off-court) that lack real vertical/spatial motion.
      3. Selects the best moving track (favoring tracks starting near the server's hands/body).
      4. Interpolates short occlusion gaps (up to `max_interp_gap` frames) within the chosen track.
    """
    num_frames = len(raw_candidates_per_frame)
    max_speed = max(max_speed_px_per_frame, frame_width * 0.045)

    # --- Step 1: Multi-Track Kinematic Association ---
    tracks = []  # Each track: {"entries": [(frame_idx, cand), ...], "vel": np.array([vx, vy])}

    for i in range(num_frames):
        cands = raw_candidates_per_frame[i]
        if not cands:
            continue

        # Compute all valid (cost, track_idx, cand_idx) pairs for active tracks
        pairs = []
        for t_idx, trk in enumerate(tracks):
            last_i, last_cand = trk["entries"][-1]
            dt = i - last_i
            if dt <= 0 or dt > max_interp_gap:
                continue

            last_pos = np.array(last_cand["center"], dtype=float)
            pred_pos = last_pos + trk["vel"] * dt

            for c_idx, cand in enumerate(cands):
                pos = np.array(cand["center"], dtype=float)
                dist_last = float(np.linalg.norm(pos - last_pos))
                if dist_last > max_speed * dt:
                    continue

                dist_pred = float(np.linalg.norm(pos - pred_pos))
                # Use predicted distance once track has velocity; otherwise distance from last point
                metric = dist_pred if len(trk["entries"]) >= 2 else dist_last
                cost = metric - 15.0 * cand["conf"]
                pairs.append((cost, t_idx, c_idx))

        pairs.sort(key=lambda x: x[0])
        used_tracks = set()
        used_cands = set()

        for _, t_idx, c_idx in pairs:
            if t_idx in used_tracks or c_idx in used_cands:
                continue
            trk = tracks[t_idx]
            last_i, last_cand = trk["entries"][-1]
            dt = i - last_i
            prev_pos = np.array(last_cand["center"], dtype=float)
            curr_pos = np.array(cands[c_idx]["center"], dtype=float)
            inst_vel = (curr_pos - prev_pos) / float(dt)
            if len(trk["entries"]) == 1:
                trk["vel"] = inst_vel
            else:
                trk["vel"] = 0.6 * inst_vel + 0.4 * trk["vel"]
            trk["entries"].append((i, cands[c_idx]))
            used_tracks.add(t_idx)
            used_cands.add(c_idx)

        # Start new tracks for unmatched detections
        for c_idx, cand in enumerate(cands):
            if c_idx not in used_cands:
                tracks.append({"entries": [(i, cand)], "vel": np.array([0.0, 0.0])})

    # --- Step 2: Reject Stationary False Positives & Score Moving Tracks ---
    min_points = max(4, min_cluster_neighbors + 2)
    min_y_span = frame_height * 0.08  # Real serve toss + flight moves far more than 8% of frame height

    best_track = None
    best_score = -1e9

    for trk in tracks:
        entries = trk["entries"]
        if len(entries) < min_points:
            continue

        xs = np.array([c["center"][0] for _, c in entries], dtype=float)
        ys = np.array([c["center"][1] for _, c in entries], dtype=float)
        y_span = float(ys.max() - ys.min())

        step_speeds = []
        for k in range(1, len(entries)):
            dt = entries[k][0] - entries[k - 1][0]
            dist = float(np.hypot(xs[k] - xs[k - 1], ys[k] - ys[k - 1]))
            step_speeds.append(dist / max(1.0, float(dt)))
        p85_speed = float(np.percentile(step_speeds, 85)) if step_speeds else 0.0

        # Reject stationary background balls/objects (e.g. stray balls sitting off-court)
        if y_span < min_y_span or p85_speed < 4.0:
            continue

        mean_conf = float(np.mean([c["conf"] for _, c in entries]))
        # Base score rewards long, high-vertical-range, confident moving trajectories
        score = (y_span / max(1.0, float(frame_height))) * 100.0 + len(entries) * 1.5 + mean_conf * 20.0

        # Strong bonus if the track begins near the player's hands/body
        if player_kps_list is not None:
            start_frame, start_cand = entries[0]
            kps = player_kps_list[start_frame] if start_frame < len(player_kps_list) else None
            if kps:
                sx, sy = start_cand["center"]
                ref_dists = []
                for jname in ("left_wrist", "right_wrist", "nose", "left_shoulder", "right_shoulder"):
                    pt = kps.get(jname)
                    if pt and pt[0] > 0 and pt[1] > 0:
                        ref_dists.append(float(np.hypot(sx - pt[0], sy - pt[1])))
                if ref_dists:
                    min_dist_norm = min(ref_dists) / max(1.0, float(frame_width))
                    if min_dist_norm < 0.25:
                        score += 60.0 * (1.0 - min_dist_norm / 0.25)

        if score > best_score:
            best_score = score
            best_track = trk

    filtered = [None] * num_frames
    if best_track is None:
        return filtered

    for frame_i, cand in best_track["entries"]:
        filtered[frame_i] = {
            "center": cand["center"],
            "conf": cand["conf"],
            "label": cand["label"],
            "interpolated": False,
        }

    # --- Step 3: Interpolate Short Occlusion Gaps Within the Selected Track ---
    valid_indices = [i for i, item in enumerate(filtered) if item is not None]
    for k in range(len(valid_indices) - 1):
        idx_a = valid_indices[k]
        idx_b = valid_indices[k + 1]
        gap = idx_b - idx_a

        if 1 < gap <= max_interp_gap:
            p_a = np.array(filtered[idx_a]["center"], dtype=float)
            p_b = np.array(filtered[idx_b]["center"], dtype=float)
            if float(np.linalg.norm(p_b - p_a)) > max_speed * gap:
                continue

            for step in range(1, gap):
                alpha = step / float(gap)
                interp_pt = (1.0 - alpha) * p_a + alpha * p_b
                filtered[idx_a + step] = {
                    "center": [round(float(interp_pt[0]), 2), round(float(interp_pt[1]), 2)],
                    "conf": 0.0,
                    "label": "interpolated",
                    "interpolated": True,
                }

    return filtered


def extend_ball_tail_with_motion(
    filtered,
    raw_frames,
    max_tail_misses=4,
    max_interp_gap=4,
):
    """
    When YOLO loses the small fast ball near/behind the net mesh at the end of a serve,
    uses 3-frame positive motion differencing inside a tight ROI around the predicted
    trajectory to track the ball through the net to its bounce and rebound.
    """
    valid = [i for i, item in enumerate(filtered) if item is not None and not item.get("interpolated", False)]
    if len(valid) < 3:
        return filtered

    last_i = valid[-1]
    if last_i >= len(raw_frames) - 1:
        return filtered

    # Estimate exit velocity from the last few real YOLO points
    prev_i = valid[-2]
    p_prev = np.array(filtered[prev_i]["center"], dtype=float)
    p_curr = np.array(filtered[last_i]["center"], dtype=float)
    vel = (p_curr - p_prev) / max(1.0, float(last_i - prev_i))

    # Only extend tail if the ball is moving downward toward the court
    if vel[1] <= 0.5:
        return filtered

    h, w = raw_frames[0].shape[:2]
    scale = w / 1920.0
    min_area = max(4, int(round(5 * scale * scale)))
    max_area = int(round(220 * scale * scale))
    rx = int(round(26 * scale))
    ry = int(round(26 * scale))

    # Only convert the tail slice (plus 2 prior frames) to grayscale for speed
    t_start = max(0, last_i - 2)
    grays = {
        k: cv2.cvtColor(raw_frames[k], cv2.COLOR_BGR2GRAY).astype(np.float32)
        for k in range(t_start, len(raw_frames))
    }

    misses = 0
    tail_points = []  # (frame_idx, [x, y])

    for t in range(last_i + 1, len(raw_frames)):
        d_prev = np.clip(grays[t] - grays[max(t_start, t - 2)], 0, 255)
        if t + 2 < len(raw_frames):
            d_next = np.clip(grays[t] - grays[t + 2], 0, 255)
            diff = np.minimum(d_prev, d_next)
        elif t + 1 < len(raw_frames):
            d_next = np.clip(grays[t] - grays[t + 1], 0, 255)
            diff = np.minimum(d_prev, d_next)
        else:
            d_prev1 = np.clip(grays[t] - grays[t - 1], 0, 255)
            diff = np.minimum(d_prev, d_prev1)

        cx, cy = int(round(p_curr[0])), int(round(p_curr[1]))
        x0, x1 = max(0, cx - rx), min(w, cx + rx)
        y0, y1 = max(0, cy - ry), min(h, cy + ry)
        if x1 <= x0 or y1 <= y0:
            break

        roi = diff[y0:y1, x0:x1]
        _, mask = cv2.threshold(roi.astype(np.uint8), 20, 255, cv2.THRESH_BINARY)
        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(mask)

        pred = p_curr + vel
        best = None
        best_score = 1e9

        for lbl in range(1, num_labels):
            area = int(stats[lbl, cv2.CC_STAT_AREA])
            bw = int(stats[lbl, cv2.CC_STAT_WIDTH])
            bh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
            if area < min_area or area > max_area:
                continue
            if max(bw, bh) / max(1, min(bw, bh)) > 3.5:
                continue

            peak = float(roi[labels == lbl].max())
            if peak < 40.0:
                continue

            gx = x0 + float(centroids[lbl][0])
            gy = y0 + float(centroids[lbl][1])
            d_last = float(np.hypot(gx - p_curr[0], gy - p_curr[1]))
            if d_last < 2.0 * scale:
                continue
            d_pred = float(np.hypot(gx - pred[0], gy - pred[1]))

            score = min(d_pred, d_last + 5.0 * scale) - 0.1 * peak
            if score < best_score:
                best_score = score
                best = (gx, gy, peak)

        if best is not None:
            gx, gy, peak = best
            new_p = np.array([gx, gy], dtype=float)
            dt = misses + 1
            inst_vel = (new_p - p_curr) / float(dt)
            vel = 0.7 * inst_vel + 0.3 * vel
            p_curr = new_p
            misses = 0
            tail_points.append((t, [round(gx, 2), round(gy, 2)]))
            filtered[t] = {
                "center": [round(gx, 2), round(gy, 2)],
                "conf": round(min(0.99, peak / 255.0), 3),
                "label": "motion_tail",
                "interpolated": False,
            }
        else:
            misses += 1
            if misses > max_tail_misses:
                break
            p_curr = p_curr + vel

    # Interpolate any 1-to-max_interp_gap frame occlusion (e.g. behind white net tape)
    all_tail = [last_i] + [t for t, _ in tail_points]
    for k in range(len(all_tail) - 1):
        idx_a = all_tail[k]
        idx_b = all_tail[k + 1]
        gap = idx_b - idx_a
        if 1 < gap <= max_interp_gap:
            p_a = np.array(filtered[idx_a]["center"], dtype=float)
            p_b = np.array(filtered[idx_b]["center"], dtype=float)
            for step in range(1, gap):
                alpha = step / float(gap)
                interp_pt = (1.0 - alpha) * p_a + alpha * p_b
                filtered[idx_a + step] = {
                    "center": [round(float(interp_pt[0]), 2), round(float(interp_pt[1]), 2)],
                    "conf": 0.0,
                    "label": "interpolated",
                    "interpolated": True,
                }

    return filtered


def run_combined_tracker(
    video_path="Videos/tennis4.mp4",
    output_dir="/Users/christophmissall/Desktop/Tennis_334/TennisVisualizer/results",
    show_window=True,
):
    os.makedirs(output_dir, exist_ok=True)

    pose_model = YOLO("yolo26m-pose.pt")
    ball_model = YOLO("training/yolo11s.pt")

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise FileNotFoundError(f"Could not open video: {video_path}")

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 60.0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    video_name = os.path.splitext(os.path.basename(video_path))[0]
    out_video_path = os.path.join(output_dir, f"{video_name}_tracked.mp4")
    out_json_path = os.path.join(output_dir, f"{video_name}_tracking.json")

    raw_frames = []
    player_kps_list = []
    raw_ball_candidates = []

    print(f"Pass 1/2: Running pose & ball detection on '{video_path}'...")
    frame_id = 0
    while True:
        ret, frame = cap.read()
        print(f"{frame_id} at {fps} frames ")
        frame_id+=1
        if not ret:
            break

        # 1. Detect Player Pose
        pose_res = pose_model.predict(frame, conf=0.35, device="mps", verbose=False)[0]
        player_kps = None
        if pose_res.keypoints is not None and len(pose_res.keypoints.xy) > 0:
            kps = pose_res.keypoints.xy[0].cpu().numpy()
            player_kps = {
                KP_NAMES[i]: [round(float(kps[i][0]), 2), round(float(kps[i][1]), 2)]
                for i in range(len(KP_NAMES))
            }

        # 2. Collect ALL candidate ball detections (instead of only top-1)
        ball_res = ball_model.predict(
            frame,
            classes=[29, 32],  # 29 = frisbee, 32 = sports ball
            conf=0.15,
            imgsz=1280,
            device="mps",
            verbose=False,
        )[0]

        frame_cands = []
        if len(ball_res.boxes) > 0:
            for b_idx in range(len(ball_res.boxes)):
                box = ball_res.boxes.xyxy[b_idx].cpu().numpy()
                conf = float(ball_res.boxes.conf[b_idx])
                cls_id = int(ball_res.boxes.cls[b_idx])
                cx = round(float(0.5 * (box[0] + box[2])), 2)
                cy = round(float(0.5 * (box[1] + box[3])), 2)
                frame_cands.append({
                    "center": [cx, cy],
                    "bbox": [round(float(v), 1) for v in box],
                    "conf": round(conf, 3),
                    "label": ball_model.names[cls_id],
                })

        raw_frames.append(frame)
        player_kps_list.append(player_kps)
        raw_ball_candidates.append(frame_cands)

    cap.release()

    # --- Pass 2: Filter outliers & interpolate missing gaps ---
    print("Pass 2/2: Filtering false-positive jumps & interpolating trajectory gaps...")
    clean_balls = filter_and_interpolate_ball(
        raw_ball_candidates,
        frame_width=width,
        frame_height=height,
        player_kps_list=player_kps_list,
        max_speed_px_per_frame=95.0,  # Tune higher (e.g., 130) if serve smash moves >95 px/frame
        min_cluster_neighbors=2,      # Requires agreement across at least 2 nearby frames
        max_interp_gap=10,            # Interpolates across gaps up to 10 frames
    )
    clean_balls = extend_ball_tail_with_motion(clean_balls, raw_frames)

    writer = cv2.VideoWriter(
        out_video_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
    )

    frames_log = []
    ball_trail = []

    for frame_idx, frame in enumerate(raw_frames):
        print(frame_idx)
        vis = frame.copy()
        player_kps = player_kps_list[frame_idx]
        ball_info = clean_balls[frame_idx]

        # Draw Player Skeleton
        if player_kps is not None:
            pts = list(player_kps.values())
            for i, j in SKELETON_EDGES:
                if pts[i][0] > 0 and pts[j][0] > 0:
                    cv2.line(
                        vis,
                        (int(pts[i][0]), int(pts[i][1])),
                        (int(pts[j][0]), int(pts[j][1])),
                        (255, 200, 0), 2, cv2.LINE_AA
                    )
            for pt in pts:
                if pt[0] > 0:
                    cv2.circle(vis, (int(pt[0]), int(pt[1])), 4, (0, 255, 128), -1)

        # Draw Filtered / Interpolated Ball
        if ball_info is not None:
            cx, cy = int(ball_info["center"][0]), int(ball_info["center"][1])
            if ball_info["interpolated"]:
                # Orange circle for interpolated frames
                cv2.circle(vis, (cx, cy), 7, (0, 165, 255), 2, cv2.LINE_AA)
                cv2.putText(
                    vis, "interp", (cx + 10, cy - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 165, 255), 1, cv2.LINE_AA
                )
            else:
                # Yellow circle + red center for verified detections
                cv2.circle(vis, (cx, cy), 8, (0, 255, 255), 2, cv2.LINE_AA)
                cv2.circle(vis, (cx, cy), 3, (0, 0, 255), -1)
                cv2.putText(
                    vis, f"{ball_info['label']} {ball_info['conf']:.2f}",
                    (cx + 10, cy - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2, cv2.LINE_AA
                )

        ball_trail.append(ball_info["center"] if ball_info else None)

        # Draw Continuous Ball Trajectory Trail
        for k in range(1, len(ball_trail)):
            if ball_trail[k - 1] is not None and ball_trail[k] is not None:
                p1 = (int(ball_trail[k - 1][0]), int(ball_trail[k - 1][1]))
                p2 = (int(ball_trail[k][0]), int(ball_trail[k][1]))
                cv2.line(vis, p1, p2, (0, 255, 255), 2, cv2.LINE_AA)

        frames_log.append({
            "frame": frame_idx,
            "time": round(frame_idx / fps, 4),
            "player_keypoints_2d": player_kps,
            "ball_2d": ball_info,
        })

        writer.write(vis)
        if show_window:
            cv2.imshow("Filtered Player & Ball Tracking (Press 'q' to quit)", vis)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                show_window = False

    writer.release()
    cv2.destroyAllWindows()

    with open(out_json_path, "w") as f:
        json.dump({"video": video_path, "fps": fps, "frames": frames_log}, f, indent=2)

    print(f"[OK] Saved filtered video -> {out_video_path}")
    print(f"[OK] Saved clean 2D tracking JSON -> {out_json_path}")


if __name__ == "__main__":
    run_combined_tracker("cv/Videos/tennis4.mp4", "cv/results")

import threading
import time
from pathlib import Path
from PIL import Image, ImageTk
import cv2

from ultralytics import YOLO

from . import context
from . import utils
from . import config


# Load models once
def _load_model():
    if context.model is None:
        try:
            context.model = YOLO(str(config.MODEL_PATH))
        except Exception as e:
            utils.log(f"ERROR loading vehicle model -> {e}")

    if context.bike_model is None:
        try:
            context.bike_model = YOLO(str(config.BIKE_MODEL_PATH))
        except Exception as e:
            utils.log(f"ERROR loading bike model -> {e}")


def _extract_best_detection(result, custom_names=None):
    """Return (class_name, confidence_pct) for the highest-confidence box in a YOLO result."""
    best_name = None
    best_conf = -1.0

    for box in result.boxes:
        cls = int(box.cls[0])
        conf = float(box.conf[0]) * 100
        if custom_names is not None and 0 <= cls < len(custom_names):
            name = custom_names[cls]
        else:
            name = result.names.get(cls, "Unknown")

        if conf > best_conf:
            best_conf = conf
            best_name = name

    return best_name, best_conf


def _detect_combined(frame):
    """Run custom vehicle model and COCO bike model on a BGR frame and overlay boxes."""
    plotted = frame.copy()
    best_name = None
    best_conf = -1.0

    if context.model is not None:
        res_custom = context.model(frame, verbose=False)[0]
        plotted = res_custom.plot(img=plotted)
        name, conf = _extract_best_detection(res_custom, config.CLASS_NAMES)
        if name and conf > best_conf:
            best_name, best_conf = name, conf

    if context.bike_model is not None:
        res_bike = context.bike_model(frame, classes=config.BIKE_COCO_CLASSES, verbose=False)[0]
        plotted = res_bike.plot(img=plotted)
        name, conf = _extract_best_detection(res_bike)
        if name and conf > best_conf:
            best_name, best_conf = name, conf

    rgb = cv2.cvtColor(plotted, cv2.COLOR_BGR2RGB)
    return rgb, best_name, best_conf


def _update_panel_and_status(rgb, detected_class, conf_val, log_prefix: str, idle_status: str, idle_detail: str):
    """Display an RGB frame in the UI panel and log any detected object."""
    pil_frame = Image.fromarray(rgb)
    imgtk = ImageTk.PhotoImage(pil_frame.resize((800, 500)))

    if context.panel:
        context.panel.config(image=imgtk)
        context.panel.image = imgtk

    if detected_class:
        context.status_label.config(text=f"STATUS: {detected_class} DETECTED")
        context.detail_label.config(text=f"CONFIDENCE: {conf_val:.2f}%")
        utils.log(f"{log_prefix}: {detected_class} ({conf_val:.2f}%)")

        timestamp = time.strftime("%H:%M:%S")
        utils.add_thumbnail_to_log(pil_frame, f"{timestamp} — {detected_class}")
        utils.play_beep()
    else:
        context.status_label.config(text=idle_status)
        context.detail_label.config(text=idle_detail)


def detect_image():
    _load_model()

    file_path = context.root.tk.call('tk_getOpenFile', '-title', 'Select Image', '-filetypes', '{{Images} {.jpg .jpeg .png}}')
    if not file_path:
        return

    utils.log(f"Image selected: {file_path}")

    context.status_label.config(text="STATUS: IMAGE SCAN ACTIVE")
    context.detail_label.config(text="DETAIL: Running model...")
    utils.start_loader()
    context.root.update_idletasks()

    try:
        frame = cv2.imread(file_path)
        if frame is None:
            raise ValueError("Cannot read selected image file.")

        rgb, detected_class, conf_val = _detect_combined(frame)
        pil_img = Image.fromarray(rgb)
        utils.show_pil_image(pil_img)

        if detected_class:
            context.status_label.config(text=f"STATUS: {detected_class} DETECTED")
            context.detail_label.config(text=f"CONFIDENCE: {conf_val:.2f}%")
            utils.log(f"Detected: {detected_class} ({conf_val:.2f}%)")

            timestamp = time.strftime("%H:%M:%S")
            utils.add_thumbnail_to_log(pil_img, f"{timestamp} — {detected_class}")
            utils.play_beep()
        else:
            context.status_label.config(text="STATUS: NO DETECTION")
            context.detail_label.config(text="DETAIL: No vehicle found.")
            utils.log("No vehicle detected.")

    except Exception as e:
        utils.log(f"ERROR: {e}")

    finally:
        utils.stop_loader()


def detect_video():
    file_path = context.root.tk.call('tk_getOpenFile', '-title', 'Select Video', '-filetypes', '{{Videos} {.mp4 .avi .mkv .mov}}')
    if not file_path:
        return

    t = threading.Thread(target=process_video, args=(file_path,))
    t.daemon = True
    t.start()


def process_video(file_path: str):
    _load_model()
    context.stop_all = False

    utils.log(f"Video selected: {file_path}")
    context.status_label.config(text="STATUS: VIDEO SCAN ACTIVE")
    context.detail_label.config(text="DETAIL: Processing video frames...")

    utils.start_loader()
    context.root.update_idletasks()
    time.sleep(0.5)
    utils.stop_loader()

    cap = cv2.VideoCapture(file_path)
    if not cap.isOpened():
        context.status_label.config(text="STATUS: ERROR")
        context.detail_label.config(text="DETAIL: Cannot open video file.")
        utils.log("ERROR: Cannot open video file.")
        return

    utils.log("Video detection started.")

    try:
        while not context.stop_all:
            ret, frame = cap.read()
            if not ret:
                break

            try:
                rgb, det_name, conf = _detect_combined(frame)
            except Exception as e:
                utils.log(f"Model inference error: {e}")
                break

            _update_panel_and_status(
                rgb,
                det_name,
                conf,
                "Video detected",
                "STATUS: VIDEO SCAN ACTIVE",
                "DETAIL: Scanning frames...",
            )

            context.root.update_idletasks()
            time.sleep(0.01)

        if context.stop_all:
            context.status_label.config(text="STATUS: VIDEO STOPPED")
            context.detail_label.config(text="DETAIL: Feed stopped by user.")
            utils.log("Video stopped by user.")
        else:
            context.status_label.config(text="STATUS: VIDEO COMPLETED")
            context.detail_label.config(text="DETAIL: All frames processed.")
            utils.log("Video processing finished.")

    except Exception as e:
        utils.log(f"ERROR video detection -> {e}")

    finally:
        cap.release()


def run_webcam():
    _load_model()
    context.stop_all = False

    utils.log("Starting webcam...")
    context.status_label.config(text="STATUS: LIVE MATRIX FEED")
    context.detail_label.config(text="DETAIL: Camera connected.")

    utils.start_loader()
    time.sleep(0.5)
    utils.stop_loader()

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        utils.log("ERROR: Webcam not found.")
        context.status_label.config(text="STATUS: ERROR")
        context.detail_label.config(text="DETAIL: Webcam not found.")
        return

    utils.log("Webcam Online.")

    try:
        while not context.stop_all:
            ret, frame = cap.read()
            if not ret:
                break

            try:
                rgb, current_class, conf = _detect_combined(frame)
            except Exception as e:
                utils.log(f"Model inference error (webcam): {e}")
                break

            _update_panel_and_status(
                rgb,
                current_class,
                conf,
                "Webcam detected",
                "STATUS: LIVE MATRIX FEED",
                "DETAIL: Scanning...",
            )

            context.root.update_idletasks()
            time.sleep(0.01)

    finally:
        cap.release()
        context.status_label.config(text="STATUS: FEED TERMINATED")
        context.detail_label.config(text="DETAIL: Connection closed.")
        utils.log("Webcam stopped.")


def start_webcam():
    t = threading.Thread(target=run_webcam)
    t.daemon = True
    t.start()


def stop_all_func():
    context.stop_all = True
    utils.log("STOP command received: Stopping all feeds.")

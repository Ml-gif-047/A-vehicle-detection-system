from pathlib import Path

# PATH CONFIG
BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models" / "best.pt"
BIKE_MODEL_PATH = BASE_DIR / "yolov8n.pt"
BIKE_COCO_CLASSES = [1, 3]  # COCO class IDs: 1 = bicycle, 3 = motorcycle

# CLASS LIST (5 CLASSES)
CLASS_NAMES = ["big bus", "big truck", "bus-l-", "bus-s-", "car", "mid truck", "small bus", "small truck", "truck-l-", "truck-m-", "truck-s-", "truck-xl-"]

BG = "#160825"           # Dark green background
SIDEBAR_BG = "#291647"   # Slightly lighter sidebar
PANEL_BG = "#331B52"     # Panel background
BTN_BG = "#7017d6"       # Button normal
BTN_HOVER = "#4b1197"    # Button hover
TEXT = "#1f0336"         # Main text
MUTED = "#674285"        # Muted text
ACCENT = "#ceb0ff"       # Accent color for highlights
ACCENT_SOFT = "#28084D"  # Soft accent / panel edges

import os
import argparse
from PIL import Image, ImageTk, ImageDraw, ImageFont
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox

# determine best resampling filter for current Pillow version
try:
    RESAMPLE = Image.Resampling.LANCZOS
except AttributeError:
    RESAMPLE = getattr(Image, 'LANCZOS', getattr(Image, 'ANTIALIAS', Image.NEAREST))

def get_image_list(root, exts={'.jpg', '.jpeg', '.png', '.bmp', '.tif', '.tiff'}):
    imgs = []
    for dirpath, _, filenames in os.walk(root):
        for f in filenames:
            if os.path.splitext(f.lower())[1] in exts:
                imgs.append(os.path.join(dirpath, f))
    imgs.sort()
    return imgs

class AnnotatorApp:
    def __init__(self, root_path):
        self.root_path = root_path
        self.images = get_image_list(root_path)
        if not self.images:
            raise RuntimeError(f"No images found under {root_path}")
        self.idx = 0
        self.boxes = []  # boxes in original image coordinates: (x1,y1,x2,y2)
        self.cur_rect_id = None
        self.color = (255, 0, 0)  # default RGB
        self.scale_factor = 1.0
        self._build_ui()
        self._load_image()

    def _build_ui(self):
        self.win = tk.Tk()
        self.win.title("Annotator")
        # main frame
        main = ttk.Frame(self.win, padding=6)
        main.grid(row=0, column=0, sticky="nsew")
        self.win.rowconfigure(0, weight=1)
        self.win.columnconfigure(0, weight=1)

        # Canvas for image
        self.canvas = tk.Canvas(main, cursor="cross")
        self.canvas.grid(row=0, column=0, rowspan=6, sticky="nsew")
        main.rowconfigure(0, weight=1)
        main.columnconfigure(0, weight=1)

        # Controls
        ttk.Label(main, text="Color (R G B):").grid(row=0, column=1, sticky="w")
        self.r_scale = tk.Scale(main, from_=0, to=255, orient=tk.HORIZONTAL, command=self._on_color_scale)
        self.g_scale = tk.Scale(main, from_=0, to=255, orient=tk.HORIZONTAL, command=self._on_color_scale)
        self.b_scale = tk.Scale(main, from_=0, to=255, orient=tk.HORIZONTAL, command=self._on_color_scale)
        self.r_scale.set(self.color[0]); self.g_scale.set(self.color[1]); self.b_scale.set(self.color[2])
        self.r_scale.grid(row=1, column=1, sticky="ew")
        self.g_scale.grid(row=2, column=1, sticky="ew")
        self.b_scale.grid(row=3, column=1, sticky="ew")

        cc_btn = ttk.Button(main, text="Choose Color", command=self._choose_color)
        cc_btn.grid(row=4, column=1, sticky="ew", pady=(6,0))

        btn_frame = ttk.Frame(main)
        btn_frame.grid(row=5, column=1, sticky="ew", pady=(8,0))
        self.save_btn = ttk.Button(btn_frame, text="Save & Next", command=self._save_and_next)
        self.skip_btn = ttk.Button(btn_frame, text="Skip", command=self._skip)
        self.reset_btn = ttk.Button(btn_frame, text="Reset Boxes", command=self._reset_boxes)
        self.quit_btn = ttk.Button(btn_frame, text="Quit", command=self._quit)
        self.save_btn.grid(row=0, column=0, padx=2)
        self.skip_btn.grid(row=0, column=1, padx=2)
        self.reset_btn.grid(row=0, column=2, padx=2)
        self.quit_btn.grid(row=0, column=3, padx=2)

        # status bar
        self.status = ttk.Label(main, text="", anchor="w")
        self.status.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(6,0))

        # canvas mouse bindings
        self.canvas.bind("<ButtonPress-1>", self._on_mouse_down)
        self.canvas.bind("<B1-Motion>", self._on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)

    def _on_color_scale(self, _=None):
        r = self.r_scale.get(); g = self.g_scale.get(); b = self.b_scale.get()
        self.color = (r, g, b)
        self._redraw_boxes_on_canvas()

    def _choose_color(self):
        col = colorchooser.askcolor(color=self.color, title="Choose box color")
        if col and col[0]:
            r, g, b = [int(x) for x in col[0]]
            self.r_scale.set(r); self.g_scale.set(g); self.b_scale.set(b)
            self._on_color_scale()

    def _load_image(self):
        path = self.images[self.idx]
        self.orig_image = Image.open(path).convert("RGB")
        self.image_w, self.image_h = self.orig_image.size
        # compute scale factor to fit screen reasonably
        max_w, max_h = 1200, 800
        sf = min(1.0, max_w / self.image_w, max_h / self.image_h)
        self.scale_factor = sf
        display_size = (int(self.image_w * sf), int(self.image_h * sf))
        # use RESAMPLE (handles Pillow versions where ANTIALIAS was removed)
        self.display_image = self.orig_image.resize(display_size, RESAMPLE)
        self.tk_image = ImageTk.PhotoImage(self.display_image)
        # clear canvas fully before placing new image (avoids leftover image items)
        self.canvas.delete("all")
        self.canvas.config(width=display_size[0], height=display_size[1])
        self.canvas_image_id = self.canvas.create_image(0, 0, anchor="nw", image=self.tk_image)
        self.boxes = []
        self._redraw_boxes_on_canvas()
        self._update_status()

    def _update_status(self):
        path = self.images[self.idx]
        label = os.path.basename(os.path.dirname(path))
        self.status.config(text=f"File: {os.path.basename(path)} ({self.idx+1}/{len(self.images)})  Label: {label}")

    def _on_mouse_down(self, event):
        # starting point in display coords
        self.start_x = event.x; self.start_y = event.y
        # create a temporary rectangle
        self.cur_rect_id = self.canvas.create_rectangle(self.start_x, self.start_y, self.start_x, self.start_y, outline=self._color_hex(), width=2)

    def _on_mouse_move(self, event):
        if self.cur_rect_id:
            self.canvas.coords(self.cur_rect_id, self.start_x, self.start_y, event.x, event.y)

    def _on_mouse_up(self, event):
        if not self.cur_rect_id:
            return
        x1, y1, x2, y2 = self.canvas.coords(self.cur_rect_id)
        # clamp to image bounds
        x1 = max(0, min(self.canvas.winfo_width(), x1))
        x2 = max(0, min(self.canvas.winfo_width(), x2))
        y1 = max(0, min(self.canvas.winfo_height(), y1))
        y2 = max(0, min(self.canvas.winfo_height(), y2))
        if abs(x2 - x1) < 4 or abs(y2 - y1) < 4:
            # too small, remove
            self.canvas.delete(self.cur_rect_id)
            self.cur_rect_id = None
            return
        # convert to original image coords
        sf = self.scale_factor
        ox1 = int(min(x1, x2) / sf); oy1 = int(min(y1, y2) / sf)
        ox2 = int(max(x1, x2) / sf); oy2 = int(max(y1, y2) / sf)
        self.boxes.append((ox1, oy1, ox2, oy2))
        # keep rectangle on canvas but update color/width
        self.canvas.itemconfigure(self.cur_rect_id, outline=self._color_hex(), width=2)
        self.cur_rect_id = None

    def _color_hex(self):
        r, g, b = self.color
        return "#%02x%02x%02x" % (r, g, b)

    def _redraw_boxes_on_canvas(self):
        # remove existing rectangle items besides the base image
        for item in self.canvas.find_all():
            if item == self.canvas_image_id:
                continue
            self.canvas.delete(item)
        # redraw rectangles from self.boxes (which are in orig coords) scaled to display
        sf = self.scale_factor
        path = self.images[self.idx]
        label = os.path.basename(os.path.dirname(path))
        for b in self.boxes:
            x1, y1, x2, y2 = b
            dx1, dy1, dx2, dy2 = int(x1*sf), int(y1*sf), int(x2*sf), int(y2*sf)
            # rectangle
            self.canvas.create_rectangle(dx1, dy1, dx2, dy2, outline=self._color_hex(), width=2)
            # label text background and text (placed above the box, if there's space; otherwise inside)
            text = label
            # compute text position and background
            pad = 4
            # estimate text width using a simple approximation (Tkinter text width measured in pixels depends on font; this is good enough)
            # create a small invisible text item to get bbox
            tid = self.canvas.create_text(0, 0, text=text, anchor="nw", font=("TkDefaultFont", 10))
            bbox = self.canvas.bbox(tid)
            if bbox:
                tw = bbox[2] - bbox[0]; th = bbox[3] - bbox[1]
            else:
                tw = len(text) * 7; th = 12
            self.canvas.delete(tid)
            tx1 = dx1
            ty1 = max(0, dy1 - th - pad)
            tx2 = tx1 + tw + pad*2
            ty2 = ty1 + th + pad
            # background rect (use same color as box)
            self.canvas.create_rectangle(tx1, ty1, tx2, ty2, fill=self._color_hex(), outline=self._color_hex())
            # text in contrasting color (white or black based on brightness)
            r,g,b = self.color
            brightness = (0.299*r + 0.587*g + 0.114*b)
            text_color = "#000000" if brightness > 186 else "#FFFFFF"
            self.canvas.create_text(tx1+pad, ty1+2, anchor="nw", text=text, fill=text_color, font=("TkDefaultFont", 10))

    def _save_and_next(self):
        path = self.images[self.idx]
        label = os.path.basename(os.path.dirname(path))
        if not self.boxes:
            if not messagebox.askyesno("No boxes", "No boxes drawn. Save anyway (will just skip saving boxes)?"):
                return
        # draw on the original image and overwrite
        img = self.orig_image.copy()
        draw = ImageDraw.Draw(img)
        # choose a font; use ImageFont.load_default() with safe fallbacks
        try:
            font = ImageFont.load_default()
        except Exception:
            font = None
        for b in self.boxes:
            # box
            draw.rectangle([b[0], b[1], b[2], b[3]], outline=tuple(self.color), width=3)
            # label background and text (place above box if space)
            text = label
            # measure text size using font methods (robust across Pillow versions)
            if font:
                try:
                    bbox = font.getbbox(text)
                    tw = bbox[2] - bbox[0]; th = bbox[3] - bbox[1]
                except Exception:
                    try:
                        tw, th = font.getsize(text)
                    except Exception:
                        tw, th = (len(text) * 6, 11)
            else:
                tw, th = (len(text) * 6, 11)
            pad = 4
            tx1 = b[0]
            ty1 = b[1] - th - pad
            if ty1 < 0:
                ty1 = b[1]  # place inside top of box if not enough space
            tx2 = tx1 + tw + pad*2
            ty2 = ty1 + th + pad
            # draw background rectangle (using same color)
            draw.rectangle([tx1, ty1, tx2, ty2], fill=tuple(self.color))
            # choose contrasting text color
            r,g,b = self.color
            brightness = (0.299*r + 0.587*g + 0.114*b)
            text_color = (0,0,0) if brightness > 186 else (255,255,255)
            # draw text
            draw.text((tx1 + pad, ty1 + 1), text, fill=text_color, font=font)
        try:
            img.save(path)
        except Exception as e:
            messagebox.showerror("Save error", f"Failed to overwrite image:\n{e}")
            return
        # write annotation file
        ann_path = os.path.splitext(path)[0] + ".txt"
        try:
            with open(ann_path, "w", encoding="utf-8") as f:
                for b in self.boxes:
                    f.write(f"{label} {b[0]} {b[1]} {b[2]} {b[3]}\n")
        except Exception as e:
            messagebox.showerror("Write error", f"Failed to write annotation file:\n{e}")
            return
        # next image
        self.idx += 1
        if self.idx >= len(self.images):
            messagebox.showinfo("Done", "All images processed.")
            self.win.quit()
            return
        self._load_image()

    def _skip(self):
        self.idx += 1
        if self.idx >= len(self.images):
            messagebox.showinfo("Done", "All images processed.")
            self.win.quit()
            return
        self._load_image()

    def _reset_boxes(self):
        self.boxes = []
        self._redraw_boxes_on_canvas()

    def _quit(self):
        self.win.quit()

def main():
    parser = argparse.ArgumentParser(description="Simple Tkinter image annotator (click-drag to draw boxes)")
    parser.add_argument('--dataset', '-d', required=False,
                        default=r"d:\Main Project\Annotate\dataset",
                        help="Path to dataset root. Images will be scanned recursively.")
    args = parser.parse_args()
    root = args.dataset
    try:
        app = AnnotatorApp(root)
    except Exception as e:
        print("Error:", e)
        return
    app.win.mainloop()
    print("Done.")

if __name__ == "__main__":
    main()
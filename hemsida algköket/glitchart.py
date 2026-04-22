#!/usr/bin/env python3
"""
Glitch Art Generator v2
=======================
Paste from clipboard, chain destructive glitch effects with adjustable intensity.
Dependencies: pip install pillow
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk, ImageGrab, ImageChops
import random
import math

# Pillow version compatibility
try:
    RESAMPLE = Image.Resampling.LANCZOS
except AttributeError:
    RESAMPLE = Image.LANCZOS


class GlitchApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Glitch Art Generator")
        self.root.geometry("1500x800")
        self.root.configure(bg="#050505")

        self.generations = []
        self.selected_index = 0
        self.iterations = tk.IntVar(value=1)

        self.build_ui()

        # Keyboard shortcuts
        self.root.bind("<Control-v>", lambda e: self.load_clipboard())
        self.root.bind("<Control-s>", lambda e: self.save_selected())

        # Try auto-load on start
        self.root.after(500, self.load_clipboard)

    # ==================== UI ====================

    def build_ui(self):
        # ---- Top Control Bar ----
        bar = tk.Frame(self.root, bg="#050505")
        bar.pack(fill=tk.X, padx=10, pady=8)

        tk.Button(bar, text="📋 Paste Clipboard (Ctrl+V)", bg="#1a1a1a", fg="#0f0",
                  activebackground="#333", font=("Segoe UI", 10),
                  command=self.load_clipboard).pack(side=tk.LEFT, padx=4)

        tk.Button(bar, text="💾 Save Selected (Ctrl+S)", bg="#1a1a1a", fg="#0f0",
                  activebackground="#333", font=("Segoe UI", 10),
                  command=self.save_selected).pack(side=tk.LEFT, padx=4)

        tk.Button(bar, text="🗑 Clear Timeline", bg="#1a1a1a", fg="#f44",
                  activebackground="#333", font=("Segoe UI", 10),
                  command=self.clear_all).pack(side=tk.LEFT, padx=4)

        tk.Label(bar, text="Iterations:", bg="#050505", fg="#888",
                 font=("Segoe UI", 10)).pack(side=tk.LEFT, padx=(25, 4))

        spin = ttk.Spinbar(bar, from_=1, to=50, textvariable=self.iterations, width=5)
        spin.pack(side=tk.LEFT)

        # ---- Effect Selector ----
        fx = tk.Frame(self.root, bg="#050505")
        fx.pack(fill=tk.X, padx=10, pady=2)

        self.effects_map = self._build_effects_map()
        self.effect_combo = ttk.Combobox(fx, values=list(self.effects_map.keys()),
                                         state="readonly", width=35, font=("Consolas", 10))
        self.effect_combo.current(0)
        self.effect_combo.pack(side=tk.LEFT, padx=4)
        self.effect_combo.bind("<Return>", lambda e: self.apply_selected())

        tk.Button(fx, text="▶ Apply Effect", bg="#0a0", fg="#000",
                  activebackground="#0f0", font=("Segoe UI", 10, "bold"),
                  command=self.apply_selected).pack(side=tk.LEFT, padx=4)

        tk.Button(fx, text="🎲 Random Glitch", bg="#a60", fg="#000",
                  activebackground="#fa0", font=("Segoe UI", 10, "bold"),
                  command=self.apply_random_glitch).pack(side=tk.LEFT, padx=4)

        # ---- Horizontal Gallery ----
        gallery = tk.Frame(self.root, bg="#050505")
        gallery.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.canvas = tk.Canvas(gallery, bg="#0a0a0a", highlightthickness=0)
        self.hbar = ttk.Scrollbar(gallery, orient=tk.HORIZONTAL, command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=self.hbar.set)

        self.hbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.inner = tk.Frame(self.canvas, bg="#0a0a0a")
        self.canvas_window = self.canvas.create_window((0, 0), window=self.inner, anchor=tk.NW)

        self.inner.bind("<Configure>",
                         lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",
                         lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width))

        # Mousewheel horizontal scroll (Windows/macOS/Linux)
        self._bind_wheel(self.root)

        # Click-drag to pan
        self.canvas.bind("<ButtonPress-1>", self._start_pan)
        self.canvas.bind("<B1-Motion>", self._do_pan)

        # ---- Status ----
        self.status = tk.Label(self.root, text="Copy an image and hit Paste (or Ctrl+V)",
                               bg="#050505", fg="#666", font=("Consolas", 9), anchor=tk.W)
        self.status.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=4)

    def _bind_wheel(self, widget):
        # Windows / macOS
        widget.bind("<MouseWheel>", self._on_wheel)
        # Linux
        widget.bind("<Button-4>", self._on_wheel)
        widget.bind("<Button-5>", self._on_wheel)
        for child in widget.winfo_children():
            self._bind_wheel(child)

    def _on_wheel(self, event):
        if event.num == 4:          # Linux scroll up
            self.canvas.xview_scroll(-4, "units")
        elif event.num == 5:        # Linux scroll down
            self.canvas.xview_scroll(4, "units")
        else:
            # Windows (delta 120) / macOS (varies)
            delta = event.delta
            if abs(delta) < 100:    # macOS small deltas
                delta = delta * 10
            self.canvas.xview_scroll(int(-1 * (delta / 120)), "units")

    def _start_pan(self, event):
        self.canvas.scan_mark(event.x, 0)

    def _do_pan(self, event):
        self.canvas.scan_dragto(event.x, 0, gain=1)

    # ==================== TIMELINE ====================

    def add_generation(self, pil_img, label_text):
        thumb = pil_img.copy()
        thumb.thumbnail((340, 340), RESAMPLE)

        photo = ImageTk.PhotoImage(thumb)
        idx = len(self.generations)

        frame = tk.Frame(self.inner, bg="#151515", bd=2, relief=tk.RIDGE)
        frame.grid(row=0, column=idx, padx=8, pady=8, sticky=tk.N)

        lbl_img = tk.Label(frame, image=photo, bg="#151515")
        lbl_img.pack(padx=4, pady=4)
        lbl_img.image = photo

        lbl_txt = tk.Label(frame, text=f"Gen {idx}\n{label_text}",
                           bg="#151515", fg="#0f0", font=("Consolas", 9),
                           justify=tk.CENTER)
        lbl_txt.pack()

        btn = tk.Button(frame, text="● Active Base" if idx == 0 else "Use as Base",
                        bg="#0f0" if idx == 0 else "#2a2a2a",
                        fg="#000" if idx == 0 else "#fff",
                        font=("Segoe UI", 8),
                        command=lambda i=idx: self.select_base(i))
        btn.pack(pady=3, fill=tk.X, padx=4)
        frame.select_btn = btn

        self.generations.append({
            "pil": pil_img,
            "thumb": thumb,
            "photo": photo,
            "frame": frame,
            "label": label_text
        })
        self.selected_index = idx
        self._update_highlights()

        self.canvas.update_idletasks()
        self.canvas.xview_moveto(1.0)

    def select_base(self, index):
        self.selected_index = index
        self._update_highlights()
        self.status.config(text=f"Base → Gen {index}: {self.generations[index]['label']}")

    def _update_highlights(self):
        for i, gen in enumerate(self.generations):
            if i == self.selected_index:
                gen["frame"].config(bg="#0f0")
                gen["frame"].select_btn.config(bg="#0f0", fg="#000", text="● Active Base")
            else:
                gen["frame"].config(bg="#151515")
                gen["frame"].select_btn.config(bg="#2a2a2a", fg="#fff", text="Use as Base")

    def clear_all(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.generations.clear()
        self.selected_index = 0

    # ==================== I/O ====================

    def load_clipboard(self):
        try:
            img = ImageGrab.grabclipboard()
            if img is None:
                self.status.config(text="Clipboard empty. Copy an image first.")
                return
            if isinstance(img, list):
                img = Image.open(img[0])
            if img.mode != "RGB":
                img = img.convert("RGB")

            self.clear_all()
            self.add_generation(img, "Original")
            self.status.config(text=f"Pasted {img.size[0]}×{img.size[1]}")
        except Exception as e:
            self.status.config(text=f"Paste error: {e}")

    def save_selected(self):
        if not self.generations:
            return
        img = self.generations[self.selected_index]["pil"]
        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("All files", "*.*")]
        )
        if path:
            img.save(path)
            self.status.config(text=f"Saved Gen {self.selected_index} → {path}")

    # ==================== EFFECTS ENGINE ====================

    def _build_effects_map(self):
        return {
            "Invert Every Other (Checkerboard)": self.invert_every_other,
            "Average Interpolate (Striped Blur)": self.average_interpolate,
            "Random Shade Shift": self.random_shade_shift,
            "Pixel Drag (Horizontal Smear)": self.pixel_drag,
            "RGB Channel Shift": self.channel_shift,
            "Scanline Drop (Thick Bands)": self.scanline_drop,
            "RG Split (Trippy Half-Color)": self.rg_split,
            "RGB Mosaic (2×2 Bayer)": self.rgb_mosaic,
            "Pixel Sort (Brightness Strips)": self.pixel_sort,
            "Block Datamosh": self.block_datamosh,
            "Noise Blast": self.noise_blast,
            "Bit Crush (Low Color)": self.bit_crush,
            "Color Bleed": self.color_bleed,
            "Row Wave (Sine Offset)": self.row_wave,
            "Interlace Tear": self.interlace_tear,
            "Mirror Slices": self.mirror_slices,
            "Dissolve Scatter": self.dissolve_scatter,
            "Chromatic Aberration": self.chromatic_aberration,
            "Posterize Shift": self.posterize_shift,
            "Quantum Dither": self.quantum_dither,
            "Strip Glitch (Random Shifts)": self.strip_glitch,
            "Vertical Glitch (Column Shift)": self.vertical_glitch,
        }

    def apply_selected(self):
        name = self.effect_combo.get()
        func = self.effects_map[name]
        self._run_effect(func, name)

    def apply_random_glitch(self):
        pool = list(self.effects_map.values())
        result = self.generations[self.selected_index]["pil"].copy() if self.generations else None
        if result is None:
            messagebox.showwarning("No Image", "Paste an image first!")
            return
        iters = self.iterations.get()
        names = []
        for _ in range(iters):
            f = random.choice(pool)
            result = f(result)
            # reverse lookup name
            for k, v in self.effects_map.items():
                if v == f:
                    names.append(k.split()[0])
                    break
        label = "Random: " + "+".join(names)
        self.add_generation(result, label)
        self.status.config(text=f"Random glitch chain x{iters} → Gen {len(self.generations)-1}")

    def _run_effect(self, func, name):
        if not self.generations:
            messagebox.showwarning("No Image", "Paste an image first!")
            return

        base = self.generations[self.selected_index]["pil"].copy()
        iters = self.iterations.get()

        self.status.config(text=f"Running {name} ×{iters}…")
        self.root.update_idletasks()

        try:
            for _ in range(iters):
                base = func(base)
            short = name.split("(")[0].strip()
            label = f"{short} x{iters}" if iters > 1 else short
            self.add_generation(base, label)
            self.status.config(text=f"{label} → Gen {len(self.generations)-1}")
        except Exception as e:
            messagebox.showerror("Effect Error", f"{name} failed:\n{e}")

    # ==================== GLITCH ALGORITHMS ====================

    def invert_every_other(self, img):
        px = img.load()
        w, h = img.size
        out = img.copy()
        ox = out.load()
        for y in range(h):
            for x in range(w):
                if (x + y) % 2 == 0:
                    r, g, b = px[x, y]
                    ox[x, y] = (255 - r, 255 - g, 255 - b)
                else:
                    ox[x, y] = px[x, y]
        return out

    def average_interpolate(self, img):
        """Vertical blur stripes — every other column becomes the average of its neighbors."""
        px = img.load()
        w, h = img.size
        out = img.copy()
        ox = out.load()
        for y in range(h):
            for x in range(0, w, 2):
                left = px[max(0, x - 1), y]
                right = px[min(w - 1, x + 1), y]
                ox[x, y] = tuple((l + r) // 2 for l, r in zip(left, right))
        return out

    def random_shade_shift(self, img):
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                ox[x, y] = (
                    max(0, min(255, r + random.randint(-40, 40))),
                    max(0, min(255, g + random.randint(-40, 40))),
                    max(0, min(255, b + random.randint(-40, 40))),
                )
        return out

    def pixel_drag(self, img):
        """Stretch every 3rd pixel to 4 wide, overwriting neighbors."""
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        for y in range(h):
            x = 0
            while x < w:
                c = px[x, y]
                for dx in range(4):
                    if x + dx < w:
                        ox[x + dx, y] = c
                x += 3
        return out

    def channel_shift(self, img):
        r, g, b = img.split()
        r = ImageChops.offset(r, random.randint(-25, 25), 0)
        g = ImageChops.offset(g, random.randint(-25, 25), 0)
        b = ImageChops.offset(b, random.randint(-25, 25), 0)
        return Image.merge("RGB", (r, g, b))

    def scanline_drop(self, img):
        """Thick horizontal bands — each row of 4 becomes identical."""
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        for y in range(h):
            src_y = (y // 4) * 4
            if src_y >= h:
                src_y = h - 1
            for x in range(w):
                ox[x, y] = px[x, src_y]
        return out

    def rg_split(self, img):
        """Odd pixels red channel only, even pixels green channel only. Trippy."""
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                if (x + y) % 2 == 0:
                    ox[x, y] = (r, 0, 0)
                else:
                    ox[x, y] = (0, g, 0)
        return out

    def rgb_mosaic(self, img):
        """2×2 Bayer pattern: each cell keeps only R, G, B, or white."""
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                if x % 2 == 0 and y % 2 == 0:
                    ox[x, y] = (r, 0, 0)
                elif x % 2 == 1 and y % 2 == 0:
                    ox[x, y] = (0, g, 0)
                elif x % 2 == 0 and y % 2 == 1:
                    ox[x, y] = (0, 0, b)
                else:
                    ox[x, y] = (r, g, b)
        return out

    def pixel_sort(self, img):
        """Sort pixels in chunks by brightness."""
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        chunk = 10
        for y in range(h):
            row = [px[x, y] for x in range(w)]
            new_row = []
            for i in range(0, w, chunk):
                piece = row[i:i + chunk]
                piece.sort(key=lambda c: sum(c))
                new_row.extend(piece)
            for x in range(w):
                ox[x, y] = new_row[x]
        return out

    def block_datamosh(self, img):
        px = img.load()
        w, h = img.size
        out = img.copy()
        ox = out.load()
        block = 24
        for by in range(0, h, block):
            for bx in range(0, w, block):
                roll = random.random()
                if roll < 0.25:
                    src_x = max(0, bx - block)
                    for y in range(by, min(by + block, h)):
                        for x in range(bx, min(bx + block, w)):
                            ox[x, y] = px[src_x + (x - bx), y]
                elif roll < 0.5:
                    src_y = max(0, by - block)
                    for y in range(by, min(by + block, h)):
                        for x in range(bx, min(bx + block, w)):
                            ox[x, y] = px[x, src_y + (y - by)]
        return out

    def noise_blast(self, img):
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                ox[x, y] = (
                    max(0, min(255, r + random.randint(-80, 80))),
                    max(0, min(255, g + random.randint(-80, 80))),
                    max(0, min(255, b + random.randint(-80, 80))),
                )
        return out

    def bit_crush(self, img):
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        step = 64
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                ox[x, y] = (
                    (r // step) * step,
                    (g // step) * step,
                    (b // step) * step,
                )
        return out

    def color_bleed(self, img):
        px = img.load()
        w, h = img.size
        out = img.copy()
        ox = out.load()
        for y in range(h):
            for x in range(w - 1, -1, -1):
                r, g, b = px[x, y]
                if (r + g + b) / 3 > 120 and x < w - 1:
                    for dx in range(1, random.randint(2, 5)):
                        if x + dx < w:
                            ox[x + dx, y] = (r, g, b)
        return out

    def row_wave(self, img):
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        for y in range(h):
            offset = int(math.sin(y / 6.0) * 25)
            for x in range(w):
                ox[x, y] = px[(x + offset) % w, y]
        return out

    def interlace_tear(self, img):
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        for y in range(h):
            offset = 8 if y % 2 == 0 else -8
            for x in range(w):
                ox[x, y] = px[(x + offset) % w, y]
        return out

    def mirror_slices(self, img):
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        size = random.randint(8, 35)
        for y in range(0, h, size):
            mirror = random.choice([True, False])
            for yy in range(y, min(y + size, h)):
                for x in range(w):
                    ox[x, yy] = px[w - 1 - x, yy] if mirror else px[x, yy]
        return out

    def dissolve_scatter(self, img):
        px = img.load()
        w, h = img.size
        out = img.copy()
        ox = out.load()
        swaps = (w * h) // 8
        for _ in range(swaps):
            x = random.randint(1, w - 2)
            y = random.randint(1, h - 2)
            dx = random.choice([-1, 0, 1])
            dy = random.choice([-1, 0, 1])
            ox[x, y] = px[x + dx, y + dy]
        return out

    def chromatic_aberration(self, img):
        r, g, b = img.split()
        r = ImageChops.offset(r, random.randint(-40, 40), random.randint(-5, 5))
        b = ImageChops.offset(b, random.randint(-40, 40), random.randint(-5, 5))
        return Image.merge("RGB", (r, g, b))

    def posterize_shift(self, img):
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        step = 64
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                r = (r // step) * step
                g = (g // step) * step
                b = (b // step) * step
                ox[x, y] = (g, b, r)
        return out

    def quantum_dither(self, img):
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                ox[x, y] = (
                    255 if r > 128 + random.randint(-50, 50) else 0,
                    255 if g > 128 + random.randint(-50, 50) else 0,
                    255 if b > 128 + random.randint(-50, 50) else 0,
                )
        return out

    def strip_glitch(self, img):
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        y = 0
        while y < h:
            strip = random.randint(3, 25)
            offset = random.randint(-60, 60)
            for yy in range(y, min(y + strip, h)):
                for x in range(w):
                    ox[x, yy] = px[(x + offset) % w, yy]
            y += strip
        return out

    def vertical_glitch(self, img):
        px = img.load()
        w, h = img.size
        out = Image.new("RGB", (w, h))
        ox = out.load()
        for x in range(w):
            offset = random.randint(-15, 15)
            for y in range(h):
                ox[x, y] = px[x, (y + offset) % h]
        return out


if __name__ == "__main__":
    root = tk.Tk()
    app = GlitchApp(root)
    root.mainloop()
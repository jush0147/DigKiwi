//! `sampler.rs` for Linux on X11, with the same input, output and refusals.
//! Foreground Chrome only. One immutable geometry per helper. No file or network I/O.
//! Input: browser PID, viewport in device pixels, 3 canvas rectangles (L T R B).
//! Output: exactly 200 + 16 + 60 RGB centres. No image leaves this process.
use std::io::{self, BufRead, Write};
use std::os::raw::{c_char, c_int, c_long, c_uchar, c_uint, c_ulong, c_void};
use std::ptr::{null, null_mut};
type Display = *mut c_void;
type Window = c_ulong;
#[derive(Clone, Copy, Debug, PartialEq)]
struct Rect {
    left: i32,
    top: i32,
    right: i32,
    bottom: i32,
}
#[repr(C)]
struct Attributes {
    x: c_int,
    y: c_int,
    width: c_int,
    height: c_int,
    border: c_int,
    depth: c_int,
    visual: *mut c_void,
    root: Window,
    class: c_int,
    bit_gravity: c_int,
    win_gravity: c_int,
    backing_store: c_int,
    backing_planes: c_ulong,
    backing_pixel: c_ulong,
    save_under: c_int,
    colormap: c_ulong,
    map_installed: c_int,
    map_state: c_int,
    all_event_masks: c_long,
    your_event_mask: c_long,
    do_not_propagate: c_long,
    override_redirect: c_int,
    screen: *mut c_void,
}
/// The part of XImage before its function pointers.
#[repr(C)]
struct Image {
    width: c_int,
    height: c_int,
    xoffset: c_int,
    format: c_int,
    data: *mut c_char,
    byte_order: c_int,
    bitmap_unit: c_int,
    bitmap_bit_order: c_int,
    bitmap_pad: c_int,
    depth: c_int,
    bytes_per_line: c_int,
    bits_per_pixel: c_int,
    red_mask: c_ulong,
    green_mask: c_ulong,
    blue_mask: c_ulong,
}
#[repr(C)]
struct Span {
    x: i16,
    y: i16,
    width: u16,
    height: u16,
}
/// XEvent, a union of 24 longs, filled in as an XClientMessageEvent.
#[repr(C)]
struct Message {
    kind: c_int,
    serial: c_ulong,
    send_event: c_int,
    display: Display,
    window: Window,
    message: c_ulong,
    format: c_int,
    data: [c_long; 5],
    rest: [c_long; 12],
}
#[link(name = "X11")]
extern "C" {
    fn XOpenDisplay(name: *const c_char) -> Display;
    fn XSetErrorHandler(f: unsafe extern "C" fn(Display, *mut c_void) -> c_int) -> *mut c_void;
    fn XDefaultRootWindow(d: Display) -> Window;
    fn XInternAtom(d: Display, name: *const c_char, only_existing: c_int) -> c_ulong;
    fn XGetWindowProperty(
        d: Display,
        w: Window,
        property: c_ulong,
        offset: c_long,
        length: c_long,
        delete: c_int,
        kind: c_ulong,
        actual: *mut c_ulong,
        format: *mut c_int,
        items: *mut c_ulong,
        after: *mut c_ulong,
        value: *mut *mut c_uchar,
    ) -> c_int;
    fn XQueryTree(
        d: Display,
        w: Window,
        root: *mut Window,
        parent: *mut Window,
        children: *mut *mut Window,
        n: *mut c_uint,
    ) -> c_int;
    fn XGetWindowAttributes(d: Display, w: Window, a: *mut Attributes) -> c_int;
    fn XTranslateCoordinates(
        d: Display,
        from: Window,
        to: Window,
        x: c_int,
        y: c_int,
        to_x: *mut c_int,
        to_y: *mut c_int,
        child: *mut Window,
    ) -> c_int;
    fn XGetInputFocus(d: Display, w: *mut Window, revert: *mut c_int) -> c_int;
    fn XSetInputFocus(d: Display, w: Window, revert: c_int, time: c_ulong) -> c_int;
    fn XRaiseWindow(d: Display, w: Window) -> c_int;
    fn XSendEvent(d: Display, w: Window, propagate: c_int, mask: c_long, e: *mut Message) -> c_int;
    fn XSync(d: Display, discard: c_int) -> c_int;
    fn XGetImage(
        d: Display,
        w: Window,
        x: c_int,
        y: c_int,
        width: c_uint,
        height: c_uint,
        planes: c_ulong,
        format: c_int,
    ) -> *mut Image;
    fn XGetPixel(image: *mut Image, x: c_int, y: c_int) -> c_ulong;
    fn XDestroyImage(image: *mut Image) -> c_int;
    fn XFree(p: *mut c_void) -> c_int;
}
#[link(name = "Xext")]
extern "C" {
    fn XShapeGetRectangles(
        d: Display,
        w: Window,
        kind: c_int,
        n: *mut c_int,
        order: *mut c_int,
    ) -> *mut Span;
}
const VIEWABLE: c_int = 2;
const INPUT_OUTPUT: c_int = 1;
const SHAPE_INPUT: c_int = 2;
const Z_PIXMAP: c_int = 2;

/// Windows may vanish at any time. Every call below reports that by its return value.
unsafe extern "C" fn ignore(_: Display, _: *mut c_void) -> c_int {
    0
}

struct Screen {
    d: Display,
    root: Window,
}
impl Screen {
    unsafe fn open() -> Self {
        let d = XOpenDisplay(null());
        assert!(!d.is_null(), "no X11 display");
        XSetErrorHandler(ignore);
        Self { d, root: XDefaultRootWindow(d) }
    }
    unsafe fn atom(&self, name: &str) -> c_ulong {
        XInternAtom(self.d, format!("{name}\0").as_ptr().cast(), 0)
    }
    /// A property as bytes, or as longs when it has 32-bit items.
    unsafe fn property(&self, w: Window, name: &str) -> (Vec<u8>, Vec<c_ulong>) {
        let (mut kind, mut format, mut n, mut after, mut value) = (0, 0, 0, 0, null_mut());
        let status = XGetWindowProperty(
            self.d, w, self.atom(name), 0, 4096, 0, 0, &mut kind, &mut format, &mut n, &mut after, &mut value,
        );
        let mut out = (vec![], vec![]);
        if status == 0 && !value.is_null() {
            match format {
                8 => out.0 = std::slice::from_raw_parts(value, n as usize).to_vec(),
                32 => out.1 = std::slice::from_raw_parts(value.cast::<c_ulong>(), n as usize).to_vec(),
                _ => (),
            }
        }
        if !value.is_null() {
            XFree(value.cast());
        }
        out
    }
    unsafe fn owner(&self, w: Window) -> u32 {
        self.property(w, "_NET_WM_PID").1.first().map_or(0, |&x| x as u32)
    }
    unsafe fn chrome(&self, w: Window) -> bool {
        let name = String::from_utf8_lossy(&self.property(w, "WM_CLASS").0).to_lowercase();
        name.contains("chrome") || name.contains("chromium")
    }
    unsafe fn attributes(&self, w: Window) -> Option<Attributes> {
        let mut a: Attributes = std::mem::zeroed();
        (w > 1 && XGetWindowAttributes(self.d, w, &mut a) != 0).then_some(a)
    }
    /// Parent and children, lowest first.
    unsafe fn tree(&self, w: Window) -> (Window, Vec<Window>) {
        let (mut root, mut parent, mut list, mut n) = (0, 0, null_mut(), 0);
        if XQueryTree(self.d, w, &mut root, &mut parent, &mut list, &mut n) == 0 {
            return (0, vec![]);
        }
        let mut all = vec![];
        if !list.is_null() {
            all = std::slice::from_raw_parts(list, n as usize).to_vec();
            XFree(list.cast());
        }
        (parent, all)
    }
    /// The window that stands for `w` directly on the desktop: itself or its frame.
    unsafe fn frame(&self, mut w: Window) -> Window {
        for _ in 0..32 {
            let parent = self.tree(w).0;
            if parent == self.root {
                return w;
            }
            if parent == 0 {
                break;
            }
            w = parent
        }
        0
    }
    /// Is there a window manager that tells which window is active?
    unsafe fn managed(&self) -> bool {
        let check = |w| self.property(w, "_NET_SUPPORTING_WM_CHECK").1.first().copied();
        check(self.root).map_or(false, |w| check(w) == Some(w))
    }
    unsafe fn foreground(&self) -> Window {
        if self.managed() {
            return self.property(self.root, "_NET_ACTIVE_WINDOW").1.first().copied().unwrap_or(0);
        }
        let (mut w, mut revert) = (0, 0);
        XGetInputFocus(self.d, &mut w, &mut revert);
        if w <= 1 || w == self.root { 0 } else { self.frame(w) }
    }
    /// Where the page is. Chrome draws it at the bottom of its window, without a window of its own.
    unsafe fn viewport(&self, w: Window, width: i32, height: i32) -> Option<Rect> {
        let a = self.attributes(w).filter(|a| a.map_state == VIEWABLE)?;
        let (mut x, mut y, mut child) = (0, 0, 0);
        if XTranslateCoordinates(self.d, w, self.root, 0, 0, &mut x, &mut y, &mut child) == 0 {
            return None;
        }
        // Shadows that the window draws around itself.
        let edge = self.property(w, "_GTK_FRAME_EXTENTS").1;
        let edge = |i: usize| edge.get(i).map_or(0, |&x| x as i32);
        let r = Rect { left: x + edge(0), top: y + edge(2), right: x + a.width - edge(1), bottom: y + a.height - edge(3) };
        ((r.right - r.left - width).abs() <= 2 && (0..=400).contains(&(r.bottom - r.top - height)))
            .then_some(Rect { top: r.bottom - height, ..r })
    }
    /// Windows on the desktop that take clicks, highest first, with the areas where they do.
    unsafe fn stack(&self) -> Vec<(Window, Vec<Rect>)> {
        let mut out = vec![];
        for w in self.tree(self.root).1.into_iter().rev() {
            let Some(a) = self.attributes(w) else { continue };
            if a.map_state != VIEWABLE || a.class != INPUT_OUTPUT {
                continue;
            }
            let (mut n, mut order) = (0, 0);
            let list = XShapeGetRectangles(self.d, w, SHAPE_INPUT, &mut n, &mut order);
            if list.is_null() {
                continue;
            }
            let (x, y) = (a.x + a.border, a.y + a.border);
            let areas = std::slice::from_raw_parts(list, n as usize).iter().map(|s| {
                let (left, top) = (x + s.x as i32, y + s.y as i32);
                Rect { left, top, right: left + s.width as i32, bottom: top + s.height as i32 }
            });
            out.push((w, areas.collect()));
            XFree(list.cast());
        }
        out
    }
}
unsafe fn run() {
    let s = Screen::open();
    let stdin = io::stdin();
    let mut lines = stdin.lock().lines();
    let v: Vec<i32> = lines.next().unwrap().unwrap().split_whitespace().map(|x| x.parse().unwrap()).collect();
    assert_eq!(v.len(), 15);
    assert!(v[0] > 0 && (1..=16384).contains(&v[1]) && (1..=16384).contains(&v[2]));
    let window = s.foreground();
    assert_eq!(v[0] as u32, s.owner(window), "wrong foreground process");
    assert!(s.chrome(window), "not Chrome");
    let bounds = s.viewport(window, v[1], v[2]).expect("Chrome viewport not found");
    let frame = s.frame(window);
    assert_ne!(frame, 0);
    let mut points = Vec::with_capacity(276);
    let (mut left, mut top, mut right, mut bottom) = (v[1], v[2], 0, 0);
    for (i, (w, h)) in [(10, 20), (4, 4), (4, 15)].into_iter().enumerate() {
        let a = &v[3 + i * 4..];
        assert!(a[0] >= 0 && a[1] >= 0 && a[2] <= bounds.right - bounds.left && a[3] <= bounds.bottom - bounds.top);
        let (dx, dy) = (a[2] - a[0], a[3] - a[1]);
        assert!(dx >= w * 4 && dy >= h * 4 && dx <= w * 160 && dy <= h * 160 && (dx * h - dy * w).abs() <= w + h);
        for y in 0..h {
            for x in 0..w {
                let px = a[0] + (2 * x + 1) * dx / (2 * w);
                let py = a[1] + (2 * y + 1) * dy / (2 * h);
                points.push((px, py));
                left = left.min(px);
                top = top.min(py);
                right = right.max(px);
                bottom = bottom.max(py);
            }
        }
    }
    let (w, h) = (right - left + 1, bottom - top + 1);
    assert!(w <= 3800 && h <= 3200);
    let verify = || {
        assert!(
            s.foreground() == window && s.viewport(window, v[1], v[2]) == Some(bounds),
            "focus or viewport changed"
        )
    };
    let clear = || {
        let stack = s.stack();
        for &(x, y) in &points {
            let (x, y) = (bounds.left + x, bounds.top + y);
            let hit = |r: &Rect| x >= r.left && x < r.right && y >= r.top && y < r.bottom;
            let first = stack.iter().find(|(_, areas)| areas.iter().any(hit));
            assert!(first.map(|x| x.0) == Some(frame), "obscured canvas")
        }
    };
    let mut out = io::stdout().lock();
    let mut rgb = [0u8; 828];
    for line in lines {
        assert_eq!(line.unwrap(), "sample");
        verify();
        clear();
        // The desktop as shown, whatever window it belongs to.
        let image = XGetImage(
            s.d, s.root, bounds.left + left, bounds.top + top, w as c_uint, h as c_uint, c_ulong::MAX, Z_PIXMAP,
        );
        assert!(!image.is_null(), "desktop not readable");
        verify();
        clear();
        let m = &*image;
        assert_eq!((m.red_mask, m.green_mask, m.blue_mask), (0xff0000, 0xff00, 0xff), "unknown colour format");
        for (i, &(x, y)) in points.iter().enumerate() {
            let c = XGetPixel(image, x - left, y - top);
            rgb[3 * i..3 * i + 3].copy_from_slice(&[(c >> 16) as u8, (c >> 8) as u8, c as u8]);
        }
        XDestroyImage(image);
        out.write_all(&rgb).unwrap();
        out.flush().unwrap();
    }
}

// Only an explicit launcher start may request activation, once. A zero
// launcher PID is a read-only foreground check. Never resize or send input.
unsafe fn foreground(game: u32, launcher: u32, activate: bool) -> &'static str {
    if game == 0 || game == launcher {
        return "blocked";
    }
    let s = Screen::open();
    let managed = s.managed();
    let all = if managed { s.property(s.root, "_NET_CLIENT_LIST").1 } else { s.tree(s.root).1 };
    let mut windows = vec![];
    for w in all {
        // A minimized window is not viewable. Menus and helpers are not game windows.
        let shown = s.attributes(w).map_or(false, |a| {
            a.map_state == VIEWABLE && a.class == INPUT_OUTPUT && a.override_redirect == 0 && a.width >= 200 && a.height >= 200
        });
        if shown && s.owner(w) == game && s.chrome(w) {
            windows.push(w)
        }
    }
    let [w] = windows[..] else { return "blocked" };
    let current = s.foreground();
    if current == w {
        return "ready";
    }
    if launcher == 0 || s.owner(current) != launcher || !s.chrome(current) {
        return "blocked";
    }
    if activate {
        if managed {
            // A request, as SetForegroundWindow is. The window manager may refuse.
            let mut e: Message = std::mem::zeroed();
            e.kind = 33;
            e.window = w;
            e.message = s.atom("_NET_ACTIVE_WINDOW");
            e.format = 32;
            e.data = [2, 0, current as c_long, 0, 0];
            XSendEvent(s.d, s.root, 0, 1 << 19 | 1 << 20, &mut e);
        } else {
            XRaiseWindow(s.d, w);
            XSetInputFocus(s.d, w, 1, 0);
        }
        XSync(s.d, 0);
    }
    if s.foreground() == w { "ready" } else { "waiting" }
}

fn main() {
    let mut args = std::env::args().skip(1);
    if let Some(mode) = args.next() {
        assert!(mode == "--foreground" || mode == "--activate");
        let game = args.next().unwrap().parse().unwrap();
        let launcher = args.next().unwrap().parse().unwrap();
        println!("{}", unsafe { foreground(game, launcher, mode == "--activate") });
        return;
    }
    unsafe { run() }
}

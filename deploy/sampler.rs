//! Foreground Chrome only. One immutable geometry per helper. No file or network I/O.
//! Input: browser PID, viewport in device pixels, 3 canvas rectangles (L T R B).
//! Output: exactly 200 + 16 + 60 RGB centres. No image leaves this process.
use std::io::{self, BufRead, Write};
use std::ptr::null_mut;
type Handle = isize;
#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq)]
struct Rect {
    left: i32,
    top: i32,
    right: i32,
    bottom: i32,
}
#[repr(C)]
#[derive(Clone, Copy)]
struct Point {
    x: i32,
    y: i32,
}
#[link(name = "user32")]
extern "system" {
    fn SetProcessDpiAwarenessContext(ctx: Handle) -> i32;
    fn GetForegroundWindow() -> Handle;
    fn SetForegroundWindow(h: Handle) -> i32;
    fn EnumWindows(cb: unsafe extern "system" fn(Handle, isize) -> i32, param: isize) -> i32;
    fn IsIconic(h: Handle) -> i32;
    fn GetWindowThreadProcessId(h: Handle, pid: *mut u32) -> u32;
    fn GetWindowRect(h: Handle, r: *mut Rect) -> i32;
    fn GetClassNameW(h: Handle, s: *mut u16, n: i32) -> i32;
    fn IsWindowVisible(h: Handle) -> i32;
    fn EnumChildWindows(
        h: Handle,
        cb: unsafe extern "system" fn(Handle, isize) -> i32,
        param: isize,
    ) -> i32;
    fn WindowFromPoint(p: Point) -> Handle;
    fn GetAncestor(h: Handle, flag: u32) -> Handle;
    fn GetDC(h: Handle) -> Handle;
    fn ReleaseDC(h: Handle, dc: Handle) -> i32;
}
#[link(name = "gdi32")]
extern "system" {
    fn CreateCompatibleDC(dc: Handle) -> Handle;
    fn CreateDIBSection(
        dc: Handle,
        info: *const u32,
        usage: u32,
        bits: *mut *mut u8,
        section: Handle,
        offset: u32,
    ) -> Handle;
    fn BitBlt(
        dst: Handle,
        x: i32,
        y: i32,
        w: i32,
        h: i32,
        src: Handle,
        sx: i32,
        sy: i32,
        op: u32,
    ) -> i32;
    fn SelectObject(dc: Handle, h: Handle) -> Handle;
    fn DeleteDC(dc: Handle) -> i32;
    fn DeleteObject(h: Handle) -> i32;
    fn GdiFlush() -> i32;
}
unsafe fn class(h: Handle) -> String {
    let mut b = [0u16; 96];
    let n = GetClassNameW(h, b.as_mut_ptr(), 96) as usize;
    String::from_utf16_lossy(&b[..n])
}
unsafe extern "system" fn child(h: Handle, p: isize) -> i32 {
    if IsWindowVisible(h) != 0 && class(h) == "Chrome_RenderWidgetHostHWND" {
        (*(p as *mut Vec<Handle>)).push(h);
    }
    1
}
unsafe fn rect(h: Handle) -> Rect {
    let mut r = Rect::default();
    assert_ne!(GetWindowRect(h, &mut r), 0);
    r
}
unsafe fn run() {
    assert_ne!(SetProcessDpiAwarenessContext(-4), 0);
    let stdin = io::stdin();
    let mut lines = stdin.lock().lines();
    let v: Vec<i32> = lines
        .next()
        .unwrap()
        .unwrap()
        .split_whitespace()
        .map(|x| x.parse().unwrap())
        .collect();
    assert_eq!(v.len(), 15);
    assert!(v[0] > 0 && (1..=16384).contains(&v[1]) && (1..=16384).contains(&v[2]));
    let window = GetForegroundWindow();
    let mut pid = 0;
    GetWindowThreadProcessId(window, &mut pid);
    assert_eq!(v[0] as u32, pid, "wrong foreground process");
    assert_eq!(class(window), "Chrome_WidgetWin_1");
    let mut views: Vec<Handle> = Vec::new();
    EnumChildWindows(window, child, &mut views as *mut _ as isize);
    views.retain(|&h| {
        let r = rect(h);
        (r.right - r.left - v[1]).abs() <= 2 && (r.bottom - r.top - v[2]).abs() <= 2
    });
    assert_eq!(views.len(), 1, "Chrome viewport not found");
    let view = views[0];
    let bounds = rect(view);
    let mut points = Vec::with_capacity(276);
    let mut left = v[1];
    let mut top = v[2];
    let mut right = 0;
    let mut bottom = 0;
    for (i, (w, h)) in [(10, 20), (4, 4), (4, 15)].into_iter().enumerate() {
        let a = &v[3 + i * 4..];
        assert!(
            a[0] >= 0
                && a[1] >= 0
                && a[2] <= bounds.right - bounds.left
                && a[3] <= bounds.bottom - bounds.top
        );
        let dx = a[2] - a[0];
        let dy = a[3] - a[1];
        assert!(
            dx >= w * 4
                && dy >= h * 4
                && dx <= w * 160
                && dy <= h * 160
                && (dx * h - dy * w).abs() <= w + h
        );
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
    let screen = GetDC(0);
    let mem = CreateCompatibleDC(screen);
    let mut bits = null_mut();
    // BITMAPINFOHEADER, 32-bit top-down uncompressed BGRX.
    let info = [40, w as u32, (-h) as u32, 0x00200001, 0, 0, 0, 0, 0, 0, 0];
    let bmp = CreateDIBSection(screen, info.as_ptr(), 0, &mut bits, 0, 0);
    assert!(screen != 0 && mem != 0 && bmp != 0 && !bits.is_null());
    let old = SelectObject(mem, bmp);
    assert!(old != 0 && old != -1);
    let verify = || {
        assert!(
            GetForegroundWindow() == window && IsWindowVisible(view) != 0 && rect(view) == bounds,
            "focus or viewport changed"
        );
    };
    let clear = || {
        for &(x, y) in &points {
            let p = Point {
                x: bounds.left + x,
                y: bounds.top + y,
            };
            assert!(
                GetAncestor(WindowFromPoint(p), 2) == window,
                "obscured canvas"
            );
        }
    };
    let mut out = io::stdout().lock();
    let mut rgb = [0u8; 828];
    for line in lines {
        assert_eq!(line.unwrap(), "sample");
        verify();
        clear();
        assert_ne!(
            BitBlt(
                mem,
                0,
                0,
                w,
                h,
                screen,
                bounds.left + left,
                bounds.top + top,
                0x00cc0020
            ),
            0
        );
        assert_ne!(GdiFlush(), 0);
        verify();
        for (i, &(x, y)) in points.iter().enumerate() {
            let b = bits.add((4 * ((y - top) * w + x - left)) as usize);
            rgb[3 * i..3 * i + 3].copy_from_slice(&[*b.add(2), *b.add(1), *b]);
        }
        out.write_all(&rgb).unwrap();
        out.flush().unwrap();
    }
    SelectObject(mem, old);
    DeleteObject(bmp);
    DeleteDC(mem);
    ReleaseDC(0, screen);
}
unsafe fn owner(h: Handle) -> u32 {
    let mut pid = 0;
    GetWindowThreadProcessId(h, &mut pid);
    pid
}

struct Target {
    pid: u32,
    windows: Vec<Handle>,
}

unsafe extern "system" fn find_window(h: Handle, p: isize) -> i32 {
    let target = &mut *(p as *mut Target);
    if owner(h) == target.pid && IsWindowVisible(h) != 0 && class(h) == "Chrome_WidgetWin_1" {
        target.windows.push(h);
    }
    1
}

// Only an explicit launcher start may request activation, once. A zero
// launcher PID is a read-only foreground check. Never resize or send input.
unsafe fn foreground(game: u32, launcher: u32, activate: bool) -> &'static str {
    let mut target = Target { pid: game, windows: vec![] };
    if game == 0 || game == launcher ||
        EnumWindows(find_window, &mut target as *mut _ as isize) == 0 ||
        target.windows.len() != 1 {
        return "blocked";
    }
    let h = target.windows[0];
    if IsIconic(h) != 0 {
        return "blocked";
    }
    let current = GetForegroundWindow();
    if current == h {
        return "ready";
    }
    if launcher == 0 || owner(current) != launcher || class(current) != "Chrome_WidgetWin_1" {
        return "blocked";
    }
    if activate {
        SetForegroundWindow(h);
    }
    if GetForegroundWindow() == h { "ready" } else { "waiting" }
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

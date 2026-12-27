use crate::{random, ruleset::Ruleset, CellColor, PieceType};
use std::rc::Rc;

//////////////////////////////////////////////////////////////////////////////////////////
// Game logic

#[derive(Clone)]
pub struct Stacker {
    rules: Rc<Ruleset>,
    rng_seed: u64,
    matrix: Matrix,
    deadline: Line,
    jstris_ceiling: bool,
    jstris_first_bag: bool,
    independent_rngs: bool,
    top_out: bool,
    hold_used: bool,
    cheese: Cheese,
    current: Option<Piece>,
    next: Next,
    held: Option<PieceType>,
}

#[derive(Copy, Clone, Debug, Eq, PartialEq)]
pub enum CheeseRefillMode {
    /// Legacy DigKiwi: any line clear refills up to `min_height` (4); no line clear refills up to `max_height` (9).
    Legacy,
    /// Official Jstris 100L Cheese (§2.1):
    /// - `lines == 0`: refill `min(max_height - G, unspawned)` (up to 9)
    /// - `lines > 0 && ds == 0`: refill `0` (normal line clear does NOT spawn garbage)
    /// - `ds > 0`: if `G < min_height` (3) and `unspawned > 0`, refill `1` row
    /// - `unspawned == 0`: refill `0`
    JstrisOfficial,
}

impl Default for CheeseRefillMode {
    fn default() -> Self {
        CheeseRefillMode::Legacy
    }
}

#[derive(Clone, Debug, Default)]
pub struct Config {
    pub garbage: GarbageConfig,
    pub prng_seed: Option<u64>,
    /// Official Jstris §2.3 first-bag rule: reject (S, Z) or (Z, S) as first two pieces.
    pub jstris_first_bag: bool,
    /// Decouple garbage PRNG stream from piece PRNG stream (avoids legacy #8 RNG clone).
    pub independent_rngs: bool,
    /// Official Jstris §2.4 ceiling / deadline (row 20), spawn shift, lock-out & block-out semantics.
    pub jstris_ceiling: bool,
}

impl Config {
    /// Official Jstris 100L Cheese Race configuration (§2.1–§2.4):
    /// - Initial 9 garbage rows, continuous dig down to 3 (`min_height=3, max_height=9, total=100`)
    /// - Official §2.1 refill semantics (`CheeseRefillMode::JstrisOfficial`)
    /// - Official §2.2 rounded hole transition kernel (`HoleKernel::JstrisRounded`)
    /// - Official §2.3 first-bag (S,Z)/(Z,S) rejection + independent piece/garbage RNG streams
    /// - Official §2.4 20-row visible matrix + 1-row `deadline` (y=20) lock-out / block-out semantics
    pub fn jstris_100l(seed: Option<u64>) -> Self {
        Self {
            garbage: GarbageConfig {
                min_height: 3,
                max_height: 9,
                total_lines: Some(100),
                refill_mode: CheeseRefillMode::JstrisOfficial,
                hole_kernel: random::HoleKernel::JstrisRounded,
            },
            prng_seed: seed,
            jstris_first_bag: true,
            independent_rngs: true,
            jstris_ceiling: true,
        }
    }
}

#[derive(Clone, Debug)]
pub struct GarbageConfig {
    pub min_height: usize,
    pub max_height: usize,
    pub total_lines: Option<usize>,
    pub refill_mode: CheeseRefillMode,
    pub hole_kernel: random::HoleKernel,
}

impl Default for GarbageConfig {
    fn default() -> Self {
        GarbageConfig {
            min_height: 4,
            max_height: 9,
            total_lines: None,
            refill_mode: CheeseRefillMode::Legacy,
            hole_kernel: random::HoleKernel::Uniform,
        }
    }
}

impl Stacker {
    /// Constructs a new stacker game state with ruleset `rules`.
    pub fn new(rules: Rc<Ruleset>, cfg: Config) -> Self {
        let (rng_seed, prng) = random::prng(cfg.prng_seed);
        let cheese_prng = if cfg.independent_rngs {
            random::prng_from_seed(rng_seed ^ 0x9E3779B97F4A7C15)
        } else {
            prng.clone()
        };
        let next = if cfg.jstris_first_bag {
            Next::new_jstris(&rules, prng)
        } else {
            Next::new(&rules, prng)
        };
        let cols = rules.cols as u16;
        let mut stacker = Stacker {
            matrix: Matrix::new(cols),
            deadline: Line::new(cols),
            jstris_ceiling: cfg.jstris_ceiling,
            jstris_first_bag: cfg.jstris_first_bag,
            independent_rngs: cfg.independent_rngs,
            top_out: false,
            hold_used: false,
            cheese: Cheese::new(&rules, cfg.garbage, cheese_prng),
            current: None,
            next,
            held: None,
            rules,
            rng_seed,
        };
        stacker.cheese(0, 0);
        stacker.spawn_from_queue();
        stacker
    }

    /// Constructs a Jstris-ceiling `Stacker` initialized from an explicit board, deadline,
    /// active piece, hold piece, and next preview slice (for deterministic replay verification).
    pub fn from_jstris_state(
        rules: Rc<Ruleset>,
        occupied: &[((u16, u16), CellColor)],
        deadline_cells: &[(u16, CellColor)],
        cur: PieceType,
        held: Option<PieceType>,
        previews: &[PieceType],
    ) -> Self {
        let cols = rules.cols as u16;
        let mut matrix = Matrix::new(cols);
        for &((r, c), cc) in occupied {
            if r < 20 {
                matrix.set((r as i16, c as i16), cc);
            }
        }
        let mut deadline = Line::new(cols);
        for &(c, cc) in deadline_cells {
            if c < cols && cc != ' ' {
                deadline.set(c, cc);
            }
        }
        let (_, prng) = random::prng(Some(0));
        let cheese_prng = prng.clone();
        let mut next = Next::new(&rules, prng);
        next.previews.clear();
        next.previews.extend_from_slice(previews);
        if next.previews.is_empty() {
            next.refill(rules.previews);
        }
        let mut gcfg = GarbageConfig::default();
        gcfg.total_lines = Some(0);
        gcfg.refill_mode = CheeseRefillMode::JstrisOfficial;
        gcfg.hole_kernel = random::HoleKernel::JstrisRounded;
        let mut stacker = Stacker {
            matrix,
            deadline,
            jstris_ceiling: true,
            jstris_first_bag: false,
            independent_rngs: false,
            top_out: false,
            hold_used: false,
            cheese: Cheese::new(&rules, gcfg, cheese_prng),
            current: None,
            next,
            held,
            rules,
            rng_seed: 0,
        };
        stacker.spawn(cur);
        stacker
    }

    /// Returns the ruleset used by this stacker.
    pub fn ruleset(&self) -> &Rc<Ruleset> {
        &self.rules
    }

    /// Returns the original value used to seed the PRNG.
    pub fn prng_seed(&self) -> u64 {
        self.rng_seed
    }

    /// Returns config settings used to initialize this stacker.
    pub fn config(&self) -> Config {
        Config {
            prng_seed: Some(self.rng_seed),
            garbage: self.cheese.cfg.clone(),
            jstris_first_bag: self.jstris_first_bag,
            independent_rngs: self.independent_rngs,
            jstris_ceiling: self.jstris_ceiling,
        }
    }

    /// Returns a list of all occupied cells in the matrix.
    pub fn matrix<'a>(&'a self) -> impl Iterator<Item = ((u16, u16), PieceType)> + 'a {
        self.matrix.iter()
    }

    /// Returns the 1-row Jstris `deadline` (y=20) cells (`' '` for empty).
    pub fn deadline(&self) -> &[CellColor] {
        &self.deadline.cells
    }

    /// Returns `true` if the game ended by Jstris lock-out or deadline block-out.
    pub fn is_top_out(&self) -> bool {
        self.top_out
    }

    /// Returns the current number of visible garbage rows at the bottom of the matrix.
    pub fn garbage_rows(&self) -> usize {
        self.matrix.garbage_rows()
    }

    /// Returns total garbage lines spawned so far.
    pub fn garbage_spawned(&self) -> usize {
        self.cheese.count
    }

    /// Returns `true` if the matrix is colorless.
    pub fn is_matrix_colorless(&self) -> bool {
        self.matrix.garbage_rows() == self.matrix.rows()
    }

    /// Inserts a concrete garbage line with hole at `hole_col` (respecting Jstris §2.4 deadline push).
    pub fn push_garbage_line(&mut self, hole_col: u16) {
        let cols = self.rules.cols as u16;
        if self.jstris_ceiling {
            if self.matrix.lines.len() < 20 {
                self.matrix.lines.resize_with(20, || Line::new(cols));
            }
            self.matrix.insert_below(Line::garbage(cols, hole_col));
            self.deadline = self.matrix.lines[20].clone();
            self.matrix.lines.truncate(20);
            self.matrix.trim_empty_top();
        } else {
            self.matrix.insert_below(Line::garbage(cols, hole_col));
        }
    }

    /// Inserts the appropriate number of cheese rows to the bottom of the matrix.
    fn cheese(&mut self, lines_cleared: usize, ds_cleared: usize) {
        if self.jstris_ceiling {
            let cols = self.rules.cols as u16;
            let prev_count = self.cheese.count;
            if self.matrix.lines.len() < 20 {
                self.matrix.lines.resize_with(20, || Line::new(cols));
            }
            self.cheese.generate(&mut self.matrix, lines_cleared, ds_cleared);
            if self.cheese.count > prev_count && self.matrix.lines.len() > 20 {
                self.deadline = self.matrix.lines[20].clone();
            }
            self.matrix.lines.truncate(20);
            self.matrix.trim_empty_top();
        } else {
            self.cheese.generate(&mut self.matrix, lines_cleared, ds_cleared);
        }
    }

    /// Returns the current piece's typ, if any.
    pub fn current_piece_type(&self) -> Option<PieceType> {
        self.current.map(|pc| pc.typ)
    }

    /// Returns `(color, row, col, rot, ghost_row)` for the current piece, if any.
    pub fn current_piece(&self) -> Option<(PieceType, i16, i16, i32, i16)> {
        self.current.map(|pc| {
            let ghost_row = {
                let mut ghost = pc;
                ghost.sonic_drop(&self.matrix, &self.rules);
                ghost.origin.0
            };
            (pc.typ, pc.origin.0, pc.origin.1, pc.rot, ghost_row)
        })
    }

    /// Returns `(color, row, col, rot)` for the current piece's ghost, if any.
    pub fn current_piece_ghost(&self) -> Option<(PieceType, i16, i16, i32)> {
        self.current_piece().map(|(typ, _, j, r, g)| (typ, g, j, r))
    }

    /// Returns the current piece type being held, if any.
    pub fn held(&self) -> Option<PieceType> {
        self.held
    }

    /// Returns the list of next previews.
    pub fn next(&self) -> &[PieceType] {
        &self.next
    }

    /// Read-only oracle helper: returns `[current, next_0, next_1, ...]` up to `count` pieces
    /// by cloning the piece generator without mutating game state.
    pub fn peek_future_pieces(&self, count: usize) -> Vec<PieceType> {
        let mut out = Vec::with_capacity(count);
        if let Some(ref cur) = self.current {
            if out.len() < count {
                out.push(cur.typ);
            }
        }
        for &p in &self.next.previews {
            if out.len() >= count {
                break;
            }
            out.push(p);
        }
        if out.len() < count {
            let mut src = self.next.source.clone();
            while out.len() < count {
                out.push(src.next());
            }
        }
        out
    }

    /// Read-only oracle helper: returns the next `count` unspawned garbage hole columns
    /// by cloning the cheese hole generator without mutating game state.
    pub fn peek_future_holes(&self, count: usize) -> Vec<u16> {
        let mut out = Vec::with_capacity(count);
        let mut src = self.cheese.source.clone();
        for _ in 0..count {
            out.push(src.next_col());
        }
        out
    }

    /// Move the current piece horizontally by `dx` squares. Returns `true` if the piece
    /// moved without being obstructed.
    pub fn move_horizontal(&mut self, dx: i16) -> bool {
        if let Some(pc) = self.current.as_mut() {
            pc.try_move_by(&self.matrix, &self.rules, 0, dx)
        } else {
            false
        }
    }

    /// Rotate the current piece by `dr` rotations (negative means CCW). Returns `true` if
    /// the piece rotated without being obstructed.
    // TODO: different return value for non-kick success & kicked success.
    pub fn rotate(&mut self, dr: i32) -> bool {
        if let Some(pc) = self.current.as_mut() {
            pc.try_rot_by(&self.matrix, &self.rules, dr)
        } else {
            false
        }
    }

    /// Drop the current piece all the way to the floor. Returns `true` if the piece moved
    /// at all as a result.
    pub fn sonic_drop(&mut self) -> bool {
        if let Some(pc) = self.current.as_mut() {
            pc.sonic_drop(&self.matrix, &self.rules) > 0
        } else {
            false
        }
    }

    /// Hard drop the current piece. Returns `(lines_cleared, garbage_cleared)`.
    pub fn hard_drop(&mut self) -> (usize, usize) {
        if !self.jstris_ceiling {
            let (n, ds) = match self.current.take() {
                Some(mut pc) => {
                    pc.sonic_drop(&self.matrix, &self.rules);
                    for coord in pc.coords(&self.rules) {
                        self.matrix.set(coord, pc.typ);
                    }
                    self.matrix.sift()
                }
                None => (0, 0),
            };
            self.cheese(n, ds);
            self.hold_used = false;
            self.spawn_from_queue();
            return (n, ds);
        }

        // Official Jstris §2.4 hard-drop lock-out + 20-row visible matrix + 1-row deadline (y=20)
        let cols = self.rules.cols as u16;
        let (n, ds) = match self.current.take() {
            Some(mut pc) => {
                pc.sonic_drop(&self.matrix, &self.rules);
                let mut above_top = 0usize;
                let mut total = 0usize;
                for (i, j) in pc.coords(&self.rules) {
                    total += 1;
                    if i >= 0 && i < 20 {
                        self.matrix.set((i, j), pc.typ);
                    } else {
                        above_top += 1;
                        if i == 20 && j >= 0 && (j as u16) < cols {
                            if self.deadline.get(j as u16).is_none() {
                                self.deadline.set(j as u16, pc.typ);
                            }
                        }
                    }
                }
                if total > 0 && above_top == total {
                    self.top_out = true;
                }
                // Sift rows 0..20 together with deadline at row 20 (exact match to Jstris GameCore)
                if self.matrix.lines.len() < 20 {
                    self.matrix.lines.resize_with(20, || Line::new(cols));
                }
                self.matrix.lines.truncate(20);
                self.matrix
                    .lines
                    .push(std::mem::replace(&mut self.deadline, Line::new(cols)));
                let cleared = self.matrix.sift();
                if self.matrix.lines.len() > 20 {
                    self.deadline = self.matrix.lines.remove(20);
                }
                self.matrix.trim_empty_top();
                cleared
            }
            None => (0, 0),
        };
        self.cheese(n, ds);
        self.hold_used = false;
        if self.top_out {
            self.current = None;
        } else {
            self.spawn_from_queue();
        }
        (n, ds)
    }

    /// Hold the current piece. Returns `true` if the piece was held, or `false` if the
    /// hold queue was just used and cannot be swapped again.
    pub fn hold(&mut self) -> bool {
        if self.top_out || self.hold_used || self.current.is_none() {
            return false;
        }
        self.hold_used = true;
        let prev = self.current_piece_type();
        if let Some(held) = std::mem::replace(&mut self.held, prev) {
            self.spawn(held);
        } else {
            // no hold piece, so grab one from the queue
            self.spawn_from_queue();
        }
        true
    }

    /// Moves the current piece back to its original spawn location.
    pub fn reset_piece(&mut self) {
        if let Some(typ) = self.current_piece_type() {
            self.spawn(typ);
        }
    }

    /// Spawns a new piece with the next piece type from the queue.
    fn spawn_from_queue(&mut self) {
        if let Some(typ) = self.next.next() {
            self.spawn(typ);
        } else {
            self.current = None;
        }
    }

    /// Sets the current piece to a new piece of type `typ`. Checks for top out conditions.
    fn spawn(&mut self, typ: PieceType) {
        if !self.jstris_ceiling {
            let pc = Piece::new(&self.rules, typ);
            if !pc.coords(&self.rules).any(|c| self.matrix.get(c).is_some()) {
                self.current = Some(pc);
            }
            return;
        }
        // Official Jstris §2.4 spawn: shift up by 1 if row 19 (matrix[0]) overlaps;
        // top-out if any spawned cell overlaps `deadline` (row 20).
        let mut pc = Piece::new(&self.rules, typ);
        if pc
            .coords(&self.rules)
            .any(|(i, j)| i == 19 && self.matrix.get((19, j)).is_some())
        {
            pc.origin.0 += 1;
        }
        let cols = self.rules.cols as u16;
        if pc.coords(&self.rules).any(|(i, j)| {
            i == 20 && j >= 0 && (j as u16) < cols && self.deadline.get(j as u16).is_some()
        }) {
            self.top_out = true;
            self.current = None;
        } else {
            self.current = Some(pc);
        }
    }

    /// "Freezes" the game state by making all the blocks "frozen" ('H'), turning off
    /// further cheese generation, and preventing the queue from generating any pieces
    /// beyond the visible previews.
    pub fn freeze(&mut self) {
        self.matrix.freeze();
        self.cheese.set_total(0);
        // TODO: transform queue into static queue w/o 7-bag
    }
}

impl std::fmt::Debug for Stacker {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        write!(f, "queue: ")?;
        for &c in self.next() {
            write!(f, "{}", c)?;
        }
        if let Some(c) = self.held() {
            write!(f, ", hold: {}", c)?;
        }
        write!(f, "\n{:?}", self.matrix)?;
        Ok(())
    }
}

//////////////////////////////////////////////////////////////////////////////////////////
// Matrix

/// Represents a matrix of colored cells.
#[derive(Clone)]
struct Matrix {
    /// Number of columns per line.
    cols: u16,
    /// Matrix row data.
    lines: Vec<Line>,
}

impl Matrix {
    /// Construct a new matrix with `cols` number of columns.
    fn new(cols: u16) -> Self {
        let lines = vec![];
        Matrix { cols, lines }
    }

    /// Returns the cell at coordinate `(i, j)`, if present.
    fn get(&self, (i, j): (i16, i16)) -> Option<CellColor> {
        if i < 0 || j < 0 || j >= self.cols as i16 {
            Some('H')
        } else if i >= self.lines.len() as i16 {
            None
        } else {
            self.lines[i as usize].get(j as u16)
        }
    }

    /// Fills the cell at `(i, j)` to contain color `cc`.
    fn set(&mut self, (i, j): (i16, i16), cc: CellColor) {
        if i < 0 || j < 0 || j >= self.cols as i16 {
            return;
        } else if i >= self.lines.len() as i16 {
            let cols = self.cols;
            let new_line = || Line::new(cols);
            self.lines.resize_with((i + 1) as usize, new_line);
        }
        self.lines[i as usize].set(j as u16, cc);
    }

    /// Removes full rows from the matrix. Returns `(lines_cleared, garbage_cleared)`.
    fn sift(&mut self) -> (usize, usize) {
        let mut lines_cleared = 0;
        let mut garbage_cleared = 0;
        let mut dst_idx = 0;
        for src_idx in 0..self.lines.len() {
            let line = &self.lines[src_idx];
            if line.is_full() {
                lines_cleared += 1;
                if line.is_garbage() {
                    garbage_cleared += 1;
                }
            } else {
                self.lines.swap(src_idx, dst_idx);
                dst_idx += 1;
            }
        }
        self.lines.resize_with(dst_idx, || unreachable!());
        (lines_cleared, garbage_cleared)
    }

    /// Inserts a line, `line` onto the bottom of the matrix.
    fn insert_below(&mut self, line: Line) {
        self.lines.insert(0, line);
    }

    /// Removes trailing empty lines from the top of the matrix.
    fn trim_empty_top(&mut self) {
        while let Some(last) = self.lines.last() {
            if last.cells.iter().all(|&c| c == ' ') {
                self.lines.pop();
            } else {
                break;
            }
        }
    }

    fn rows(&self) -> usize {
        self.lines.len()
    }

    /// Returns the number of rows that are garbage lines.
    fn garbage_rows(&self) -> usize {
        self.lines.iter().take_while(|ln| ln.is_garbage()).count()
    }

    /// Returns `((i, j), cc)` for each coordinate `(i, j)` occupied with color `cc`.
    fn iter<'a>(&'a self) -> impl Iterator<Item = ((u16, u16), CellColor)> + 'a {
        let lines = self.lines.iter().enumerate();
        lines.flat_map(|(i, ln)| ln.iter().map(move |(j, cc)| ((i as u16, j), cc)))
    }

    /// Replaces all occupid cells with 'H'.
    fn freeze(&mut self) {
        for line in self.lines.iter_mut() {
            line.freeze();
        }
    }
}

/// Represents a single line in a matrix.
#[derive(Clone)]
struct Line {
    /// The cells in this line.
    cells: Vec<CellColor>,
}

impl Line {
    /// Construct an empty line with the given number of columns.
    fn new(cols: u16) -> Self {
        let cells = vec![' '; cols as usize];
        Line { cells }
    }

    /// Constructs a "garbage" line that is `cols` columns wide, with empty column at
    /// `hole`.
    fn garbage(cols: u16, hole: u16) -> Self {
        let cells = (0..cols)
            .map(|col| if col == hole { ' ' } else { 'G' })
            .collect();
        Line { cells }
    }

    /// Returns the cell at column `j`, if present.
    fn get(&self, j: u16) -> Option<PieceType> {
        match self.cells[j as usize] {
            ' ' => None,
            c => Some(c),
        }
    }

    /// Fills the cell at column `j` to contain color `cc`.
    fn set(&mut self, j: u16, cc: CellColor) {
        assert!(cc != ' ');
        self.cells[j as usize] = cc;
    }

    /// Returns `true` if every cell in this row is filled.
    fn is_full(&self) -> bool {
        self.cells.iter().all(|&c| c != ' ')
    }

    /// Returns `true` if this is a garbage line.
    fn is_garbage(&self) -> bool {
        // only need to look at 2 cells because at most one of them will be empty and the
        // other garbage.
        self.cells.iter().take(2).any(|&c| c == 'G')
    }

    /// Returns `(j, cc)` for each column `j` occupied with color `cc`.
    fn iter<'a>(&'a self) -> impl Iterator<Item = (u16, CellColor)> + 'a {
        let cells = self.cells.iter().cloned().enumerate();
        cells
            .filter(|&(_, cc)| cc != ' ')
            .map(|(j, cc)| (j as u16, cc))
    }

    /// Replaces all occupid cells with 'H'.
    fn freeze(&mut self) {
        for cell in self.cells.iter_mut() {
            if *cell != ' ' {
                *cell = 'H';
            }
        }
    }
}

impl std::fmt::Debug for Matrix {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        for (i, line) in self.lines.iter().rev().enumerate() {
            if i > 0 {
                write!(f, "\n|")?;
            } else {
                write!(f, "|")?;
            }
            for cc in line.cells.iter() {
                write!(f, "{}", cc)?;
            }
            write!(f, "|")?;
        }
        Ok(())
    }
}

//////////////////////////////////////////////////////////////////////////////////////////
// Current piece

/// Represents a poly-mino being controlled by the player.
#[derive(Copy, Clone)]
struct Piece {
    /// The poly-mino type.
    typ: PieceType,
    /// The origin coordinate of the piece. Note that row/column may be negative while the
    /// piece is still entirely within the matrix, since shapes may contain empty squares
    /// on the sides.
    origin: (i16, i16),
    /// The orientation of the piece. Negative indicates counter-clockwise rotations.
    rot: i32,
}

impl Piece {
    /// Constructs a new `typ` type piece, with ruleset `rules`.
    fn new(rules: &Ruleset, typ: PieceType) -> Self {
        let origin = rules.spawn(typ);
        let rot = 0;
        Piece { typ, origin, rot }
    }

    /// Returns the coordinates of squares occupied by the piece. `rules` should be the
    /// same ruleset used to initialize this piece.
    fn coords<'r>(self, rules: &'r Ruleset) -> impl Iterator<Item = (i16, i16)> + 'r {
        rules.coords(self.typ, self.rot).map(move |(i, j)| {
            let i = (i as i16) + self.origin.0;
            let j = (j as i16) + self.origin.1;
            (i, j)
        })
    }

    /// Attempts to move the piece by offset `(i_off, j_off)`. Returns `true` if the piece
    /// was moved without colliding with `matrix`. `rules` should be the same ruleset used
    /// to initialize this piece.
    fn try_move_by(&mut self, matrix: &Matrix, rules: &Ruleset, i_off: i16, j_off: i16) -> bool {
        let mut tmp = *self;
        tmp.origin.0 += i_off;
        tmp.origin.1 += j_off;
        if tmp.coords(rules).any(|coord| matrix.get(coord).is_some()) {
            false
        } else {
            *self = tmp;
            true
        }
    }

    /// Attempts to rotate the piece by `r_off`. Returns `true` if the piece was rotated
    /// without colliding with `matrix`. The piece may be offset in the process according
    /// to the kick table. `rules` should be the same ruleset used to initialize this
    /// piece.
    fn try_rot_by(&mut self, matrix: &Matrix, rules: &Ruleset, r_off: i32) -> bool {
        for (i_off, j_off) in rules.kicks(self.typ, self.rot, self.rot + r_off) {
            let mut tmp = *self;
            tmp.origin.0 += i_off;
            tmp.origin.1 += j_off;
            tmp.rot += r_off;
            if !tmp.coords(rules).any(|coord| matrix.get(coord).is_some()) {
                *self = tmp;
                return true;
            }
        }
        false
    }

    /// "Sonic drops" the piece to the floor. Returns the number of rows that the piece
    /// fell before colliding with `matrix`. `rules` should be the same ruleset used to
    /// initialize this piece.
    fn sonic_drop(&mut self, matrix: &Matrix, rules: &Ruleset) -> u16 {
        let mut dy = 0;
        let mut tmp = *self;
        while tmp.try_move_by(matrix, rules, -1, 0) {
            dy += 1;
            *self = tmp;
        }
        dy
    }
}

//////////////////////////////////////////////////////////////////////////////////////////
// Next previews

#[derive(Clone)]
struct Next {
    previews: Vec<PieceType>,
    source: random::Pieces,
}

impl Next {
    fn new(rules: &Ruleset, prng: random::PRNG) -> Self {
        let mut next = Self {
            previews: Vec::with_capacity(rules.previews),
            source: random::Pieces::with_random_bag(prng, rules.types()),
        };
        next.refill(rules.previews);
        next
    }

    fn new_jstris(rules: &Ruleset, prng: random::PRNG) -> Self {
        let mut next = Self {
            previews: Vec::with_capacity(rules.previews),
            source: random::Pieces::with_jstris_first_bag(prng, rules.types()),
        };
        next.refill(rules.previews);
        next
    }

    fn refill(&mut self, n: usize) {
        while self.previews.len() < n {
            self.previews.push(self.source.next());
        }
    }

    fn next(&mut self) -> Option<PieceType> {
        let n = self.previews.len();
        let typ = self.previews[0];
        self.previews.remove(0);
        self.refill(n);
        Some(typ)
    }
}

impl std::ops::Deref for Next {
    type Target = [PieceType];
    fn deref(&self) -> &[PieceType] {
        &self.previews
    }
}

//////////////////////////////////////////////////////////////////////////////////////////
// Cheese rows

#[derive(Clone)]
struct Cheese {
    cfg: GarbageConfig,
    count: usize,
    source: random::CheeseCols,
}

impl Cheese {
    fn new(rules: &Ruleset, cfg: GarbageConfig, prng: random::PRNG) -> Self {
        let kernel = cfg.hole_kernel;
        Self {
            cfg,
            count: 0,
            source: random::CheeseCols::with_kernel(prng, rules.cols as _, kernel),
        }
    }

    fn set_total(&mut self, n: usize) {
        self.cfg.total_lines = Some(n);
    }

    /// Generate cheese lines, adding them to the bottom of matrix `tgt`.
    fn generate(&mut self, tgt: &mut Matrix, lines_cleared: usize, ds_cleared: usize) {
        let g = tgt.garbage_rows();
        let mut num = match self.cfg.refill_mode {
            CheeseRefillMode::Legacy => {
                let height = if lines_cleared > 0 {
                    std::cmp::min(self.cfg.min_height, self.cfg.max_height)
                } else {
                    self.cfg.max_height
                };
                height.saturating_sub(g)
            }
            CheeseRefillMode::JstrisOfficial => {
                if lines_cleared == 0 {
                    self.cfg.max_height.saturating_sub(g)
                } else if ds_cleared == 0 {
                    0
                } else if g < self.cfg.min_height {
                    1
                } else {
                    0
                }
            }
        };

        if let Some(total) = self.cfg.total_lines {
            num = std::cmp::min(num, total.saturating_sub(self.count));
        }

        for _ in 0..num {
            self.count += 1;
            let cols = self.source.cols();
            let col = self.source.next_col();
            tgt.insert_below(Line::garbage(cols, col));
        }
    }
}

#[cfg(test)]
mod test {
    use super::*;

    #[test]
    fn test_prng() {
        let cfg = Config {
            prng_seed: Some(17549539402897300681),
            garbage: GarbageConfig::default(),
            ..Default::default()
        };
        let st1 = Stacker::new(Ruleset::guideline().into(), cfg.clone());
        assert_eq!(st1.next(), &['S', 'I', 'O', 'L', 'T']);
        let st2 = Stacker::new(Ruleset::guideline().into(), cfg.clone());
        assert_eq!(st2.next(), &['S', 'I', 'O', 'L', 'T']);
        assert_eq!(
            st1.matrix().collect::<Vec<_>>(),
            st2.matrix().collect::<Vec<_>>()
        );
    }

    #[test]
    fn test_hold_once_per_lock_and_config_fidelity() {
        let rules = Rc::new(Ruleset::jstris_180());
        let cfg = Config::jstris_100l(Some(42));
        let mut st = Stacker::new(rules.clone(), cfg);
        let got_cfg = st.config();
        assert!(got_cfg.jstris_first_bag);
        assert!(got_cfg.independent_rngs);
        assert!(got_cfg.jstris_ceiling);

        let cur0 = st.current_piece_type().unwrap();
        let next0 = st.next()[0];
        assert!(st.hold());
        assert_eq!(st.held(), Some(cur0));
        assert_eq!(st.current_piece_type(), Some(next0));
        // Second hold before hard drop must be rejected without mutating state.
        assert!(!st.hold());
        assert_eq!(st.held(), Some(cur0));
        assert_eq!(st.current_piece_type(), Some(next0));

        // After hard drop, hold is available again.
        st.hard_drop();
        assert!(st.hold());
        assert_eq!(st.current_piece_type(), Some(cur0));

        // Verify I-piece CW 1->2 kick #5 matches official SRS / Jstris (-1, 2).
        let i_kicks: Vec<_> = rules.kicks('I', 1, 2).collect();
        assert_eq!(i_kicks, vec![(0, 0), (0, -1), (0, 2), (2, -1), (-1, 2)]);
    }
}

// Only linked into the offline estimator. All input about the past is
// public: the residual bag after the preview and the bottom hole.
#[cfg(feature = "conditional-evaluation")]
impl Stacker {
    /// A 100L start whose pieces come from one seed and whose garbage comes from another.
    pub fn crossed(rules: Rc<Ruleset>, pieces: u64, holes: u64) -> Self {
        let mut a = Self::new(rules.clone(), Config::jstris_100l(Some(pieces)));
        let b = Self::new(rules, Config::jstris_100l(Some(holes)));
        a.matrix = b.matrix;
        a.cheese = b.cheese;
        a
    }

    /// A 100L start with whole bags of pieces and the 100 garbage holes of a recorded game, in their order. After the pieces run out, drawn ones follow.
    pub fn dealt(rules: Rc<Ruleset>, pieces: Vec<PieceType>, holes: Vec<u16>) -> Self {
        assert_eq!(holes.len(), 100);
        let mut a = Self::new(rules.clone(), Config::jstris_100l(Some(0)));
        a.next = Next { previews: vec![], source: random::Pieces::dealt(pieces) };
        a.next.refill(rules.previews);
        a.matrix = Matrix::new(rules.cols as u16);
        a.deadline = Line::new(rules.cols as u16);
        a.cheese.count = 0;
        a.cheese.source = random::CheeseCols::dealt(holes);
        a.cheese(0, 0);
        a.spawn_from_queue();
        a
    }

    /// Stop sharing the rules with the stackers this one was cloned from or to, so that it can go to another thread. Offline studies only.
    /// `rules` must be a new copy of the same rules.
    pub fn own_rules(&mut self, rules: Ruleset) {
        self.rules = Rc::new(rules)
    }
    pub fn resample_unseen(&mut self, pieces: u64, holes: u64, residual: Vec<PieceType>) {
        let x = (0..10)
            .find(|&x| self.matrix.get((0, x)).is_none())
            .unwrap();
        self.next.source = random::Pieces::residual(pieces, residual);
        self.cheese.source = random::CheeseCols::after(holes, x as u16);
    }
}

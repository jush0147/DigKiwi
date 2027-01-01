//! Shared CLI options for v0.2 only.
use blockfish::decision::{Bound, Engine, Strategy};

pub struct Options {
    pub strategy: Strategy,
    /// Times as many sampled futures per lock, and threads to search them.
    pub samples: usize,
    pub threads: usize,
    /// Spread the sampled futures evenly, as measured in #400.
    pub even: bool,
    /// Fill the garbage up before digging when the two are nearly as good, as measured in #410.
    pub fill: bool,
    /// Times as wide are the beams over the last twelve rows, as measured in #416.
    pub end_width: usize,
    /// Score boards with the learned correction.
    pub leaf: bool,
    /// Narrow the search with depth and try the two best locks out where they are close, as measured in #284.
    pub trial: bool,
    /// The same trials without narrowing the search.
    pub trial_wide: bool,
    /// Think longer while the count expected in the end is at most the first number, for about so many milliseconds a lock.
    pub patience: Option<(u16, u64)>,
    /// Try the best locks out in cheap futures (#411), starting no more of them after so many milliseconds, 0 for no clock. With `patience` only until that takes over.
    pub steady: Option<u64>,
    /// For the whole games of research/trial_even: these trials in evenly spread futures (Neon, #433), and with half of the luck off (#417).
    pub steady_even: bool,
    /// The same for every unseen piece instead of the first.
    pub steady_each: bool,
    pub steady_half: bool,
    /// No such trials before so many locks (Neon, #434).
    pub steady_after: u16,
    /// Leave games unlikely to make the bound's target, given locks a second and the least seconds from one start to the next.
    pub leave: Option<(f64, f64)>,
    pub bound: Option<Bound>,
    pub seed: Option<u64>,
    pub uniform: bool,
    pub trace: bool,
    pub limit: Option<u16>,
}

impl Default for Options {
    fn default() -> Self {
        Self {
            strategy: Strategy::default(),
            samples: 1,
            threads: 1,
            even: false,
            fill: false,
            end_width: 1,
            leaf: false,
            trial: false,
            trial_wide: false,
            patience: None,
            steady: None,
            steady_even: false,
            steady_each: false,
            steady_half: false,
            steady_after: 0,
            leave: None,
            bound: None,
            seed: None,
            uniform: false,
            trace: false,
            limit: None,
        }
    }
}

/// The player asked for.
pub fn engine(opt: &Options) -> std::io::Result<Engine> {
    let mut engine = Engine::new(opt.strategy)?;
    engine.sample(opt.samples, opt.threads);
    if opt.even {
        engine.even()
    }
    if opt.fill {
        engine.fill()
    }
    engine.widen(opt.end_width);
    if opt.leaf {
        engine.learn()
    }
    if let (true, Some(bound)) = (opt.leaf, opt.bound) {
        engine.aim(bound.target)
    }
    engine.set_funnel(opt.trial);
    engine.set_selective_v2(opt.trial || opt.trial_wide);
    #[cfg(feature = "convert-study")]
    if let Some((line, ms)) = opt.patience {
        let target = opt.bound.map_or(165, |b| b.target);
        engine.patience(line, target, opt.threads, std::time::Duration::from_millis(ms))
    }
    #[cfg(feature = "convert-study")]
    if let Some(ms) = opt.steady {
        use blockfish::decision::SteadySpread;
        engine.steady(blockfish::decision::SteadySpend { ms, threads: opt.threads, even: opt.steady_even || opt.steady_each, spread: if opt.steady_each { SteadySpread::Each } else if opt.steady_even { SteadySpread::First } else { SteadySpread::No }, half: opt.steady_half, after: opt.steady_after, ..blockfish::decision::SteadySpend::CHEAP })
    }
    #[cfg(feature = "convert-study")]
    if let (Some((pps, every)), Some(bound)) = (opt.leave, opt.bound) {
        engine.leave(bound.target, pps, every)
    }
    Ok(engine)
}

impl Options {
    pub fn parse(simulate: bool) -> Result<Self, &'static str> {
        let mut opt = Self::default();
        let mut args = std::env::args().skip(1);
        while let Some(arg) = args.next() {
            match arg.as_str() {
                "--strategy" => opt.strategy = args.next().ok_or("missing strategy")?.parse()?,
                "--samples" | "--threads" => {
                    let n = args
                        .next()
                        .and_then(|x| x.parse().ok())
                        .filter(|n| (1..=64).contains(n))
                        .ok_or("samples and threads take 1 to 64")?;
                    if arg == "--samples" {
                        opt.samples = n
                    } else {
                        opt.threads = n
                    }
                }
                "--even" => opt.even = true,
                "--fill" => opt.fill = true,
                "--end-width" => {
                    opt.end_width = args.next().and_then(|x| x.parse().ok()).filter(|x| (1..=8).contains(x)).ok_or("end-width takes 1 to 8")?
                }
                "--leaf" => opt.leaf = true,
                "--trial" => opt.trial = true,
                "--trial-wide" => opt.trial_wide = true,
                "--patience" => {
                    opt.patience = args
                        .next()
                        .and_then(|x| x.split_once(':').and_then(|(a, b)| Some((a.parse().ok()?, b.parse().ok()?))));
                    if opt.patience.is_none() {
                        return Err("patience takes PIECES:MILLISECONDS");
                    }
                }
                "--steady" => {
                    opt.steady = Some(args.next().and_then(|x| x.parse().ok()).filter(|x| *x <= 10000).ok_or("steady takes milliseconds")?)
                }
                "--steady-even" => opt.steady_even = true,
                "--steady-each" => opt.steady_each = true,
                "--steady-half" => opt.steady_half = true,
                "--steady-after" => opt.steady_after = args.next().and_then(|x| x.parse().ok()).ok_or("steady-after takes locks")?,
                "--leave" => {
                    opt.leave = args
                        .next()
                        .and_then(|x| x.split_once(':').and_then(|(a, b)| Some((a.parse().ok()?, b.parse().ok()?))))
                        .filter(|&(pps, every): &(f64, f64)| (0.5..=20.).contains(&pps) && (0. ..=600.).contains(&every));
                    if opt.leave.is_none() {
                        return Err("leave takes PPS:SECONDS");
                    }
                }
                "--bound" => {
                    let target = args
                        .next()
                        .ok_or("missing target")?
                        .parse()
                        .map_err(|_| "invalid target")?;
                    opt.bound = Some(Bound { target });
                }
                "--seed" if simulate => {
                    opt.seed = Some(
                        args.next()
                            .ok_or("missing seed")?
                            .parse()
                            .map_err(|_| "invalid seed")?,
                    )
                }
                "--limit" if simulate => {
                    opt.limit = Some(
                        args.next()
                            .ok_or("missing limit")?
                            .parse()
                            .map_err(|_| "invalid limit")?,
                    )
                }
                "--uniform" if simulate => opt.uniform = true,
                "--trace" if simulate => opt.trace = true,
                "--version" => {
                    println!("DigKiwi {}", blockfish::version());
                    std::process::exit(0);
                }
                "--help" | "-h" => {
                    let usage = if simulate {
                        "digkiwi-play --seed N [--uniform] [--limit LOCKS] [--trace]"
                    } else {
                        "digkiwi-decide"
                    };
                    let extra = if cfg!(feature = "convert-study") {
                        "|wide|pivot|wide_v2|convert"
                    } else if cfg!(feature = "pivotal-study") {
                        "|wide|pivot"
                    } else {
                        ""
                    };
                    println!("{} [--strategy bc4|flux|kite|tilt{}] [--bound TARGET] [--samples TIMES] [--threads N] [--even] [--fill] [--end-width TIMES] [--leaf] [--trial | --trial-wide | --patience PIECES:MILLISECONDS] [--steady MILLISECONDS [--steady-even | --steady-each] [--steady-half] [--steady-after LOCKS]] [--leave PPS:SECONDS]", usage, extra);
                    std::process::exit(0);
                }
                _ => return Err("unknown option, see --help"),
            }
        }
        if opt.patience.is_some() && !(cfg!(feature = "convert-study") && opt.leaf && opt.strategy == "wide_v2".parse()?) {
            return Err("patience is for wide_v2 with --leaf");
        }
        if opt.steady.is_some() && !(cfg!(feature = "convert-study") && opt.leaf && opt.strategy == "wide_v2".parse()? && !opt.trial && !opt.trial_wide) {
            return Err("steady is for wide_v2 with --leaf and goes without trial");
        }
        if opt.steady.is_none() && (opt.steady_even || opt.steady_each || opt.steady_half || opt.steady_after > 0) {
            return Err("steady-even, steady-each, steady-half and steady-after go with steady");
        }
        if opt.fill && (opt.strategy != "wide_v2".parse()? || opt.trial || opt.trial_wide || opt.patience.is_some()) {
            return Err("fill is for wide_v2 and goes without trial and patience");
        }
        if opt.end_width > 1 && opt.strategy != "wide_v2".parse()? {
            return Err("end-width is for wide_v2");
        }
        if opt.leave.is_some() {
            if !(cfg!(feature = "convert-study") && opt.leaf && opt.strategy == "wide_v2".parse()?) {
                return Err("leave is for wide_v2 with --leaf");
            }
            if !opt.bound.map_or(false, |b| (150..=180).contains(&b.target)) {
                return Err("leave needs a bound of 150 to 180");
            }
        }
        if (opt.trial || opt.trial_wide) && !(opt.leaf && opt.patience.is_none() && !(opt.trial && opt.trial_wide)) {
            return Err("trial needs --leaf and goes without patience");
        }
        Ok(opt)
    }
}

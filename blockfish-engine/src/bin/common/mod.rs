//! Shared CLI options for v0.2 only.
use blockfish::decision::{Bound, Strategy};

pub struct Options {
    pub strategy: Strategy,
    /// Times as many sampled futures per lock, and threads to search them.
    pub samples: usize,
    pub threads: usize,
    /// Score boards with the learned correction.
    pub leaf: bool,
    pub prior: Option<i64>,
    pub margin: Option<i32>,
    pub horizon: Option<usize>,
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
            leaf: false,
            prior: None,
            margin: None,
            horizon: None,
            bound: None,
            seed: None,
            uniform: false,
            trace: false,
            limit: None,
        }
    }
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
                "--leaf" => opt.leaf = true,
                "--prior" => {
                    opt.prior = Some(args.next().ok_or("missing prior")?.parse().map_err(|_| "invalid prior")?);
                }
                "--margin" => {
                    opt.margin = Some(args.next().ok_or("missing margin")?.parse().map_err(|_| "invalid margin")?);
                }
                "--horizon" => {
                    let h: usize = args.next().ok_or("missing horizon")?.parse().map_err(|_| "invalid horizon")?;
                    if !(8..=14).contains(&h) {
                        return Err("horizon must be 8..=14");
                    }
                    opt.horizon = Some(h);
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
                    println!("{} [--strategy bc4|flux|kite|tilt{}] [--bound TARGET] [--samples TIMES] [--threads N] [--leaf]", usage, extra);
                    std::process::exit(0);
                }
                _ => return Err("unknown option, see --help"),
            }
        }
        Ok(opt)
    }
}

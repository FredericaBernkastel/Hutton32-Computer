//! Step a circuit in GHL a generation at a time, set cells at given generations and watch others:
//! the experiments behind `component-basis.html`. Commands come on standard input, a line each
//! (`#` begins a comment), coordinates are the pattern file's own, generations count from 0:
//!
//! ```text
//! rule NAME                    the rule of a universe made by the next `load` (default Hutton32b)
//! load PATH [X Y W H]          a pattern file's cells, those of the rectangle alone where given
//! set X Y S                    a cell, now
//! at T X Y S                   a cell, when the universe stands at generation T
//! watch NAME X Y               a cell's state at every generation from here on
//! frames PATH X Y W H [EVERY]  the rectangle's states, row by row, appended to PATH at every
//!                              EVERY-th generation from here on (raw bytes)
//! snap PATH X Y W H            the rectangle's states now (raw bytes)
//! run N                        N generations
//! ```
//!
//! At the end each watch is printed as `watch NAME T S T S ...`: the generation of every change of
//! the cell's state and the state it changed to, the first pair its state when the watch began.
//! Then `generation G`.

use std::{
  collections::BTreeMap,
  io::{BufRead, Write},
};

use ghl::{io::read_rle, Config, Grid, Pattern, Rect, Regime, Rule, Universe};

struct Watch {
  name: String,
  at: (i64, i64),
  changes: Vec<(u64, u8)>,
}

struct Frames {
  file: std::fs::File,
  rect: Rect,
  every: u64,
  from: u64,
}

fn main() {
  if let Err(e) = run() {
    eprintln!("basis-probe: {e}");
    std::process::exit(1);
  }
}

fn num<T: std::str::FromStr>(f: &[&str], i: usize, line: &str) -> Result<T, String> {
  f.get(i).and_then(|s| s.parse().ok()).ok_or_else(|| format!("a number is missing or wrong: {line}"))
}

fn rect(f: &[&str], i: usize, line: &str) -> Result<Rect, String> {
  Ok(Rect::new(num(f, i, line)?, num(f, i + 1, line)?, num(f, i + 2, line)?, num(f, i + 3, line)?))
}

fn run() -> Result<(), String> {
  let mut rule = "Hutton32b".to_string();
  let mut u: Option<Universe> = None;
  let mut watches: Vec<Watch> = Vec::new();
  let mut frames: Vec<Frames> = Vec::new();
  let mut edits: BTreeMap<u64, Vec<((i64, i64), u8)>> = BTreeMap::new();
  for line in std::io::stdin().lock().lines() {
    let line = line.map_err(|e| e.to_string())?;
    let text = line.split('#').next().unwrap_or("").trim();
    if text.is_empty() {
      continue;
    }
    // (a path may hold spaces: it is quoted)
    let mut f: Vec<&str> = Vec::new();
    let mut rest = text;
    while !rest.is_empty() {
      if let Some(r) = rest.strip_prefix('"') {
        let end = r.find('"').ok_or_else(|| format!("an open quote: {line}"))?;
        f.push(&r[..end]);
        rest = r[end + 1..].trim_start();
      } else {
        let end = rest.find(char::is_whitespace).unwrap_or(rest.len());
        f.push(&rest[..end]);
        rest = rest[end..].trim_start();
      }
    }
    let universe = |u: &mut Option<Universe>| -> Result<(), String> {
      if u.is_none() {
        let r = Rule::named(&rule).map_err(|e| e.to_string())?;
        // plain cells, a generation at a time: nothing here is large or regular enough for the memo
        let config = Config { regime: Some(Regime::PlainCells), detect_cycles: false, ..Config::cpu() };
        *u = Some(Universe::new(r, config).map_err(|e| e.to_string())?);
      }
      Ok(())
    };
    match f[0] {
      "rule" => rule = f.get(1).ok_or("rule NAME")?.to_string(),
      "load" => {
        universe(&mut u)?;
        let path = f.get(1).ok_or("load PATH")?;
        let text = ghl::io::read_text(path).map_err(|e| e.to_string())?;
        let (g, _) = read_rle(&text).map_err(|e| e.to_string())?;
        let (part, at) = if f.len() > 2 {
          let r = rect(&f, 2, &line)?;
          let mut part = Grid::new(r.w as usize, r.h as usize);
          for y in 0..r.h as usize {
            for x in 0..r.w as usize {
              let (sx, sy) = (r.x + x as i64, r.y + y as i64);
              if sx >= 0 && sy >= 0 && (sx as usize) < g.w && (sy as usize) < g.h {
                part.set(x, y, g.get(sx as usize, sy as usize));
              }
            }
          }
          (part, (r.x, r.y))
        } else {
          (g, (0, 0))
        };
        u.as_mut().unwrap().load(&Pattern::Cells(part), at).map_err(|e| e.to_string())?;
      }
      "set" => {
        universe(&mut u)?;
        u.as_mut().unwrap().set_cells(&[((num(&f, 1, &line)?, num(&f, 2, &line)?), num(&f, 3, &line)?)]);
      }
      "at" => edits.entry(num(&f, 1, &line)?).or_default().push(((num(&f, 2, &line)?, num(&f, 3, &line)?), num(&f, 4, &line)?)),
      "watch" => watches.push(Watch { name: f.get(1).ok_or("watch NAME X Y")?.to_string(), at: (num(&f, 2, &line)?, num(&f, 3, &line)?), changes: Vec::new() }),
      "frames" => {
        universe(&mut u)?;
        let path = f.get(1).ok_or("frames PATH X Y W H")?;
        let file = std::fs::File::create(path).map_err(|e| format!("{path}: {e}"))?;
        let every = if f.len() > 6 { num(&f, 6, &line)? } else { 1 };
        frames.push(Frames { file, rect: rect(&f, 2, &line)?, every, from: u.as_ref().unwrap().generation() });
      }
      "snap" => {
        universe(&mut u)?;
        let path = f.get(1).ok_or("snap PATH X Y W H")?;
        let r = rect(&f, 2, &line)?;
        let mut buf = vec![0u8; r.area() as usize];
        u.as_ref().unwrap().read_region(r, &mut buf);
        std::fs::write(path, &buf).map_err(|e| format!("{path}: {e}"))?;
      }
      "run" => {
        universe(&mut u)?;
        let u = u.as_mut().unwrap();
        let n: u64 = num(&f, 1, &line)?;
        let mut cell = [0u8; 1];
        let mut buf = Vec::new();
        for _ in 0..n {
          let g = u.generation();
          if let Some(cells) = edits.remove(&g) {
            u.set_cells(&cells);
          }
          for w in &mut watches {
            u.read_region(Rect::new(w.at.0, w.at.1, 1, 1), &mut cell);
            if w.changes.last().is_none_or(|c| c.1 != cell[0]) {
              w.changes.push((g, cell[0]));
            }
          }
          for fr in &mut frames {
            if (g - fr.from) % fr.every == 0 {
              buf.resize(fr.rect.area() as usize, 0);
              u.read_region(fr.rect, &mut buf);
              fr.file.write_all(&buf).map_err(|e| e.to_string())?;
            }
          }
          let r = u.step(1);
          if r.generations != 1 {
            return Err(format!("the universe did not step at generation {g}"));
          }
        }
      }
      other => return Err(format!("no such command: {other}")),
    }
  }
  let out = std::io::stdout();
  let mut out = out.lock();
  for w in &watches {
    let changes: Vec<String> = w.changes.iter().map(|c| format!("{} {}", c.0, c.1)).collect();
    writeln!(out, "watch {} {}", w.name, changes.join(" ")).map_err(|e| e.to_string())?;
  }
  writeln!(out, "generation {}", u.as_ref().map_or(0, |u| u.generation())).map_err(|e| e.to_string())?;
  Ok(())
}

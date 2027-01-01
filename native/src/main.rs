//! DASP: a character creator and a parkour course. See native/README.md.
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]
mod app;
mod character;
mod creator;
mod game;
#[cfg(test)]
mod gait;
mod pack;
mod person;
mod render;
mod shape;
mod shots;
mod sim;
mod sound;
mod store;
mod ui;
mod vk;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let r = if args.iter().any(|a| matches!(a.as_str(), "--shot" | "--thumbs" | "--film")) { shots::run(&args) } else { app::run(&args) };
    if let Err(e) = r {
        eprintln!("{e}");
        // A window program has nowhere to print to, so the reason is also kept in a file.
        let dir = store::folder();
        std::fs::create_dir_all(&dir).ok();
        std::fs::write(dir.join("problem.txt"), &e).ok();
        std::process::exit(1);
    }
}

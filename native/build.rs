//! Compiles the shaders and links the simulation, which `build.py` has built into `lib/`.
use std::{env, fs, path::PathBuf, process::Command};

fn main() {
    let here = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap());
    let out = PathBuf::from(env::var("OUT_DIR").unwrap());
    println!("cargo:rerun-if-changed=../app/shaders");
    println!("cargo:rerun-if-changed=lib");
    let mut jobs = Vec::new();
    for f in fs::read_dir(here.join("../app/shaders")).unwrap() {
        let path = f.unwrap().path();
        let name = path.file_name().unwrap().to_str().unwrap().to_string();
        if name.ends_with(".glsl") {
            continue;
        }
        // Programs that trace rays come in a second version, for cards that can.
        let traces = fs::read_to_string(&path).unwrap().contains("#ifdef RAYS");
        for rays in [false, true] {
            if rays && !traces {
                continue;
            }
            let spv = out.join(format!("{name}{}.spv", if rays { ".rays" } else { "" }));
            let mut c = Command::new("glslangValidator");
            c.args(["--target-env", "vulkan1.3", "-V", "-gVS", "--quiet"]);
            if env::var("PROFILE").unwrap() == "release" {
                c.arg("-g0");
            }
            if rays {
                c.arg("-DRAYS=1");
            }
            c.arg(format!("-I{}", here.join("../app/shaders").display())).arg(&path).arg("-o").arg(&spv);
            jobs.push((name.clone(), c.stdout(std::process::Stdio::piped()).spawn().expect("glslangValidator is needed to build the shaders (package glslang-tools, or the Vulkan SDK)")));
        }
    }
    let mut bad = false;
    for (name, job) in jobs {
        let r = job.wait_with_output().unwrap();
        if !r.status.success() {
            bad = true;
            println!("cargo:warning=shader {name} failed");
            for l in String::from_utf8_lossy(&r.stdout).lines().take(12) {
                println!("cargo:warning={l}");
            }
        }
    }
    assert!(!bad, "a shader did not compile");
    let windows = env::var("CARGO_CFG_TARGET_OS").unwrap() == "windows";
    println!("cargo:rustc-link-search=native={}", here.join("lib").join(if windows { "windows" } else { "linux" }).display());
    println!("cargo:rustc-link-lib={}", if windows { "dylib=play" } else { "static=play" });
    if !windows {
        println!("cargo:rustc-link-lib=m");
    }
}

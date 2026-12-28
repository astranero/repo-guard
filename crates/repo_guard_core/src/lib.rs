use pyo3::prelude::*;
use rayon::prelude::*;
use sha2::{Digest, Sha256};
use std::fs;

fn classify_unicode_hazard(cp: u32) -> Option<&'static str> {
    if (0x202A..=0x202E).contains(&cp)
        || (0x2066..=0x2069).contains(&cp)
        || cp == 0x061C
        || cp == 0x200E
        || cp == 0x200F
    {
        return Some("trojan_bidi");
    }
    if (0xE0000..=0xE007F).contains(&cp) || (0xE0100..=0xE01EF).contains(&cp) {
        return Some("invisible_tag");
    }
    if (0x200B..=0x200D).contains(&cp) || cp == 0xFEFF {
        return Some("zero_width");
    }
    None
}

#[pyfunction]
fn scan_unicode_hazards(py: Python<'_>, text: &str) -> Vec<(usize, u32, String)> {
    py.allow_threads(|| {
        let mut out = Vec::new();
        for (line_idx, line) in text.lines().enumerate() {
            for ch in line.chars() {
                let cp = ch as u32;
                if let Some(kind) = classify_unicode_hazard(cp) {
                    out.push((line_idx + 1, cp, kind.to_string()));
                }
            }
        }
        out
    })
}

#[pyfunction]
fn shannon_entropy(text: &str) -> f64 {
    let bytes = text.as_bytes();
    if bytes.is_empty() {
        return 0.0;
    }
    let mut counts = [0u32; 256];
    for &b in bytes {
        counts[b as usize] += 1;
    }
    let len = bytes.len() as f64;
    let mut ent = 0.0;
    for &c in &counts {
        if c > 0 {
            let p = (c as f64) / len;
            ent -= p * p.log2();
        }
    }
    ent
}

#[pyfunction]
fn batch_content_hashes(py: Python<'_>, paths: Vec<String>) -> Vec<(String, String)> {
    py.allow_threads(|| {
        paths
            .into_par_iter()
            .filter_map(|p| {
                let raw = fs::read(&p).ok()?;
                let mut hasher = Sha256::new();
                hasher.update(&raw);
                let digest = format!("{:x}", hasher.finalize());
                Some((p, digest))
            })
            .collect()
    })
}

#[pymodule]
fn repo_guard_core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(scan_unicode_hazards, m)?)?;
    m.add_function(wrap_pyfunction!(shannon_entropy, m)?)?;
    m.add_function(wrap_pyfunction!(batch_content_hashes, m)?)?;
    Ok(())
}

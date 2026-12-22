fn main() {
    println!("cargo:rustc-cdylib-link-arg=/PDBALTPATH:%_PDB%");
}

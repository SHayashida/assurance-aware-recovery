// Harnesses for an extracted copy of the upstream arithmetic, built outside core.
#[cfg(kani)]
#[kani::proof]
fn local_caller() {
    let unit = kani::any::<bool>();
    let (x, m) = if unit { (0, 1) } else { (3, 8) };
    kani::cover!(unit, "modulus-one caller reached");
    let result = unsafe { mod_inv(x, m) };
    kani::cover!(unit, "modulus-one caller returned");
    assert!(result < m, "caller range");
}

fn check_integer_inverse(x: usize, m: usize) {
    let result = unsafe { mod_inv(x, m) };
    assert_eq!((x as u128 * result as u128) % m as u128, 1 % m as u128,
               "independent reverse product");
}

#[cfg(kani)]
#[kani::proof]
fn reference_unit() {
    kani::cover!(true, "required pair reached");
    check_integer_inverse(0, 1);
    kani::cover!(true, "required pair returned");
}

#[cfg(kani)]
#[kani::proof]
#[kani::unwind(6)]
fn reference_small() {
    let k = kani::any::<u32>();
    kani::assume((1..=8).contains(&k));
    let m = 1usize << k;
    let x = kani::any::<usize>();
    kani::assume(x < m && x % 2 != 0);
    kani::cover!(m == 256, "modulus 256 reached");
    check_integer_inverse(x, m);
    kani::cover!(true, "nonunit returned");
}

#[cfg(kani)]
#[kani::proof]
#[kani::unwind(6)]
fn reference_full_nonunit() {
    let k = kani::any::<u32>();
    kani::assume((1..64).contains(&k));
    let m = 1usize << k;
    let x = kani::any::<usize>();
    kani::assume(x < m && x % 2 != 0);
    kani::cover!(k == 63, "largest modulus reached");
    check_integer_inverse(x, m);
    kani::cover!(true, "nonunit returned");
}

#[cfg(not(kani))]
fn main() {
    assert_eq!(usize::BITS, 64);
    check_integer_inverse(0, 1);
    let mut exhaustive = 1;
    for k in 1..=16 {
        let m = 1usize << k;
        for x in (1..m).step_by(2) {
            check_integer_inverse(x, m);
            exhaustive += 1;
        }
    }
    let mut boundary = 0;
    for k in 17..64 {
        let m = 1usize << k;
        for x in [1, 3, m / 2 - 1, m / 2 + 1, m - 3, m - 1] {
            check_integer_inverse(x, m);
            boundary += 1;
        }
    }
    println!("All {exhaustive} exhaustive and {boundary} boundary inputs passed");
}

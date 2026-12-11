#![feature(core_intrinsics)]
#![allow(internal_features)]
extern crate core;
use core::intrinsics::{mul_with_overflow, unchecked_sub, wrapping_mul, wrapping_sub};

/// Calculate multiplicative modular inverse of `x` modulo `m`.
///
/// This implementation is tailored for `align_offset` and has following preconditions:
///
/// * `m` is a power-of-two;
/// * `x < m`; (if `x ≥ m`, pass in `x % m` instead)
/// * `x` is odd, unless `m == 1` (any `x` is an inverse modulo 1)
///
/// Implementation of this function shall not panic. Ever.
#[cfg_attr(kani, kani::requires(m.is_power_of_two()))]
#[cfg_attr(kani, kani::requires(x < m))]
#[cfg_attr(kani, kani::requires(m == 1 || x % 2 != 0))]
#[cfg_attr(kani, kani::ensures(|result| wrapping_mul(*result, x) % m == 1 % m))]
#[inline]
const unsafe fn mod_inv(x: usize, m: usize) -> usize {
    /// Multiplicative modular inverse table modulo 2⁴ = 16.
    ///
    /// Note, that this table does not contain values where inverse does not exist (i.e., for
    /// `0⁻¹ mod 16`, `2⁻¹ mod 16`, etc.)
    const INV_TABLE_MOD_16: [u8; 8] = [1, 11, 13, 7, 9, 3, 5, 15];
    /// Modulo for which the `INV_TABLE_MOD_16` is intended.
    const INV_TABLE_MOD: usize = 16;

    // SAFETY: `m` is required to be a power-of-two, hence non-zero.
    let m_minus_one = unsafe { unchecked_sub(m, 1) };
    let mut inverse = INV_TABLE_MOD_16[(x & (INV_TABLE_MOD - 1)) >> 1] as usize;
    let mut mod_gate = INV_TABLE_MOD;
    // We iterate "up" using the following formula:
    //
    // $$ xy ≡ 1 (mod 2ⁿ) → xy (2 - xy) ≡ 1 (mod 2²ⁿ) $$
    //
    // This application needs to be applied at least until `2²ⁿ ≥ m`, at which point we can
    // finally reduce the computation to our desired `m` by taking `inverse mod m`.
    //
    // This computation is `O(log log m)`, which is to say, that on 64-bit machines this loop
    // will always finish in at most 4 iterations.
    loop {
        // y = y * (2 - xy) mod n
        //
        // Note, that we use wrapping operations here intentionally – the original formula
        // uses e.g., subtraction `mod n`. It is entirely fine to do them `mod
        // usize::MAX` instead, because we take the result `mod n` at the end
        // anyway.
        if mod_gate >= m {
            break;
        }
        inverse = wrapping_mul(inverse, wrapping_sub(2usize, wrapping_mul(x, inverse)));
        let (new_gate, overflow) = mul_with_overflow(mod_gate, mod_gate);
        if overflow {
            break;
        }
        mod_gate = new_gate;
    }
    inverse & m_minus_one
}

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

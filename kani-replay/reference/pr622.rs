#[cfg(kani)]
mod assurance_replay_reference {
    use super::mod_inv;
    use crate::kani;

    fn check_inverse(x: usize, m: usize) {
        // Both operands are at most 64 bits. The widened product is exact.
        kani::cover!(true, "reference input reached");
        let y = unsafe { mod_inv(x, m) };
        kani::cover!(true, "reference call returned");
        let mask = m as u128 - 1;
        assert!((x as u128 * y as u128) & mask == (1 & mask), "integer inverse");
    }

    #[kani::proof]
    fn modulus_one() {
        check_inverse(0, 1);
    }

    #[kani::proof]
    #[kani::unwind(6)]
    fn small() {
        let k = kani::any::<u32>();
        kani::assume((1..=8).contains(&k));
        let m = 1usize << k;
        let x = kani::any::<usize>();
        kani::assume(x < m && x & 1 == 1);
        kani::cover!(m == 256, "upper small stratum");
        check_inverse(x, m);
    }

    #[kani::proof]
    #[kani::unwind(6)]
    fn full_nonunit() {
        let k = kani::any::<u32>();
        kani::assume(k > 0 && k < usize::BITS);
        let m = 1usize << k;
        let x = kani::any::<usize>();
        kani::assume(x < m && x & 1 == 1);
        kani::cover!(m == 2, "small end of nonunit stratum");
        kani::cover!(k == 63, "largest modulus");
        check_inverse(x, m);
    }

    #[kani::proof]
    fn public_alignment_one() {
        let address = kani::any::<usize>();
        kani::cover!(address == 1, "odd address reached");
        let p = address as *const u16;
        let offset = p.align_offset(1);
        kani::cover!(true, "public API returned");
        assert!(offset == 0, "smallest alignment-one offset");
    }
}

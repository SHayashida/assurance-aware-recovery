#[cfg(kani)]
mod assurance_replay_offset {
    use crate::kani;

    #[kani::proof]
    fn dangling_zero() {
        let pointer = super::NonNull::<u16>::dangling().as_ptr();
        let output = unsafe { pointer.add(0) };
        kani::cover!(true, "zero offset returned");
        assert!(output == pointer, "zero-size offset preserves address");
    }

    #[kani::proof]
    fn allocated_nonzero() {
        let buf = [12u16, 34];
        let base = buf.as_ptr();
        let output = unsafe { base.add(1) };
        kani::cover!(true, "allocated nonzero offset returned");
        assert!(output == &buf[1] as *const u16, "one-element offset points at next element");
    }
}

#[cfg(kani)]
mod assurance_replay_metadata {
    use super::NonNull;
    use crate::kani;

    #[kani::proof]
    fn safe_construction() {
        let misaligned = kani::any::<bool>();
        let pointer = if misaligned {
            NonNull::new(1usize as *mut u16).unwrap()
        } else {
            NonNull::<u16>::dangling()
        };
        let len = kani::any::<usize>();
        kani::cover!(misaligned && len == 1, "misaligned nonempty input reached");
        kani::cover!(!misaligned && len == usize::MAX, "dangling maximum length reached");
        let result = NonNull::slice_from_raw_parts(pointer, len);
        let raw = result.as_ptr();
        kani::cover!(true, "safe constructor returned");
        assert!(crate::ptr::metadata(raw) == len, "raw slice length preserved");
        assert!(raw as *mut u16 == pointer.as_ptr(), "raw data address preserved");
    }
}

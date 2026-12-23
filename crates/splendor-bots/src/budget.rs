use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};

/// Ends a search early, from another thread.
#[derive(Clone, Debug, Default)]
pub struct Stop(Arc<AtomicBool>);

impl Stop {
    pub fn request(&self) {
        self.0.store(true, Ordering::Relaxed);
    }

    pub fn is_requested(&self) -> bool {
        self.0.load(Ordering::Relaxed)
    }
}

/// How long a search lasts. Iterations, unlike time, give repeatable results.
#[derive(Clone, Debug)]
pub struct Budget {
    iterations: u32,
    stop: Stop,
}

impl Budget {
    pub fn new(iterations: u32) -> Self {
        Budget {
            iterations,
            stop: Stop::default(),
        }
    }

    /// The result of a search that was stopped is worth little and should be dropped.
    pub fn with_stop(self, stop: Stop) -> Self {
        Budget { stop, ..self }
    }

    pub(crate) fn spend(&self, mut iterate: impl FnMut()) {
        for _ in 0..self.iterations {
            if self.stop.is_requested() {
                break;
            }
            iterate();
        }
    }
}

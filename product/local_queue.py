"""Independent single-machine FIFO policy. No subscription or geographic lanes."""
NORMAL = "normal"
SLOW = "slow"
PAID_PRIORITY = 1
FREE_PRIORITY = 2
SLOW_PRIORITY = 3

def enabled():
    return False

def slow_lane_on():
    return False

def enabled_since():
    return None

def effective_priority(priority):
    return FREE_PRIORITY

def lane_of_priority(priority):
    return NORMAL

def register_on_change(callback):
    pass

def recent_first(lane):
    return False

def free_clip_cap():
    return None

def brake_active():
    return False

def limits():
    return {"brake_clips": 0}

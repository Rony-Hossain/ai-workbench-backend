"""Checkpoint and human-approval workflow helpers."""

class InterruptManager:
    def __init__(self):
        self.checkpoints = []

    def add_checkpoint(self, data):
        self.checkpoints.append(data)

    def requires_approval(self):
        return len(self.checkpoints) > 0

import unittest
from random import Random
from collections import Counter
from gpu_sentinel.budget import budget


class Replay(unittest.TestCase):
    def scenario(self, seed):
        rng = Random(seed)
        data = [rng.randint(-3, 32) for _ in range(rng.randint(1, 150))]
        profile = dict(schema="gpulook.v1", samples=len(data), blocked=data.count(-1),
                       warming=data.count(-2), unknown=data.count(-3),
                       bins=sorted(Counter(v*256 for v in data if v >= 0).items()))
        target, reserve = rng.randint(1, 100), rng.randint(0, 2048)
        report = budget(profile, target, reserve)
        free = [v*256-reserve for v in data if v >= 0 and v*256 > reserve]
        feasible = [n for n in set(free)
                    if sum(x >= n for x in free)*100 >= len(data)*target]
        expected = max(feasible, default=None)
        self.assertEqual(report["max_workload_mib"], expected)
        self.assertEqual(report["covered"], sum(x >= (expected or 1) for x in free))
        with self.assertRaises(ValueError):
            budget(dict(profile, samples=len(data)+1), target, reserve)


for seed in range(1, 651):
    setattr(Replay, f"test_profile_{seed:03}", lambda self, n=seed: self.scenario(n))


class WorkloadTests(unittest.TestCase):
    def test_capacity_inverse(self):
        for seed in range(100):
            rng = Random(seed)
            values = [rng.randrange(20)*256 for _ in range(30)]
            profile = dict(schema="gpulook.v1", samples=35, blocked=2, warming=1,
                           unknown=2, bins=sorted(Counter(values).items()))
            report = budget(profile, rng.randint(1,100), 512, [1,1024,2048,4096])
            for item in report["workloads"]:
                self.assertEqual(item["fits"], sum(x>=item["mib"]+512 for x in values))
                self.assertEqual(item["meets_target"],item["mib"] <= (report["max_workload_mib"] or 0))
                self.assertEqual(item["fits"]+item["insufficient"]+item["unavailable"],35)

"""Pretends to be milling machines and sends their readings to EdgeSense. Needs nothing but Python.

    python simulate.py --url http://localhost:8092

One machine stays healthy. The others develop a fault, recover, and start over. The faults follow the same rules as the
dataset the model learned from, so finding them shows that the software works, not that the model is good.
"""
import argparse
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request

FAULTS = {
    "cooling fault": "the cooling is too weak for a slow, hard job",
    "overload": "the job needs more torque than usual",
    "worn tool": "the tool is not replaced in time and the job is hard",
}
HEALTHY_FOR, FAULTY_FOR = 25, 15  # readings


class Machine:
    def __init__(self, name, fault, rng):
        self.name, self.fault, self.rng = name, fault, rng
        self.air = rng.uniform(298, 301)
        self.difference = 10.0
        self.wear = rng.uniform(0, 60)
        self.count = 0

    @property
    def faulty(self):
        # The machines do not all start their fault at the same time.
        return self.fault is not None and self.count % (HEALTHY_FOR + FAULTY_FOR) >= HEALTHY_FOR

    def read(self):
        """The next reading. The values are close to those of the dataset, in the same units."""
        gauss, fault = self.rng.gauss, self.fault if self.faulty else None
        self.air += gauss(0, 0.1) + (300 - self.air) * 0.02
        self.difference += ((7.9 if fault == "cooling fault" else 10.0) - self.difference) * 0.5
        torque = {"cooling fault": 53, "overload": 70, "worn tool": 60}.get(fault, 38) + gauss(0, 4)
        speed = 1010 + 19_500 / torque + gauss(0, 25)  # turning slower gives more torque
        self.wear += self.rng.choice((2, 2, 3))
        if self.fault == "worn tool":
            if self.count % (HEALTHY_FOR + FAULTY_FOR) == 0:
                self.wear = 125.0  # a used tool, which will be worn out when the hard job comes
        elif self.wear > 190:
            self.wear = 0.0
        self.count += 1
        return {
            "device": self.name,
            "air_temperature_k": round(self.air, 1),
            "process_temperature_k": round(self.air + self.difference + gauss(0, 0.05), 1),
            "rotational_speed_rpm": round(speed),
            "torque_nm": round(torque, 1),
            "tool_wear_min": round(self.wear),
        }


def send(url, reading):
    request = urllib.request.Request(f"{url}/api/predictions", json.dumps(reading).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default=os.environ.get("API_URL", "http://localhost:8092"))
    parser.add_argument("--interval", type=float, default=1.0, help="seconds between readings of one machine")
    parser.add_argument("--readings", type=int, default=0, help="readings per machine, 0 for no end")
    parser.add_argument("--seed", type=int, default=1)
    options = parser.parse_args()

    machines = [Machine(f"mill-{number}", fault, random.Random(options.seed * 100 + number))
                for number, fault in enumerate([None, *FAULTS], start=1)]
    for machine in machines:
        print(f"{machine.name}: {machine.fault + ', ' + FAULTS[machine.fault] if machine.fault else 'healthy'}")
    print(f"Sending to {options.url}. Stop with Ctrl+C.\n", flush=True)

    last = {}  # what was printed last for each machine
    counts = {(machine.name, faulty): {"low": 0, "elevated": 0, "high": 0} for machine in machines for faulty in (False, True)}
    failed = 0
    try:
        while not options.readings or machines[0].count < options.readings:
            started = time.monotonic()
            for machine in machines:
                faulty = machine.faulty
                reading = machine.read()
                try:
                    risk = send(options.url, reading)["risk"]
                except (urllib.error.URLError, TimeoutError) as error:
                    # A late reading is of little use to a live view, so it is dropped, not sent again.
                    failed += 1
                    print(f"{machine.name}: reading {machine.count} was not accepted ({error})", flush=True)
                    continue
                counts[machine.name, faulty][risk] += 1
                if last.get(machine.name) != (faulty, risk):
                    last[machine.name] = (faulty, risk)
                    print(f"{machine.name}: reading {machine.count:3d}  {machine.fault if faulty else 'healthy':14s} {risk} risk", flush=True)
            time.sleep(max(0, options.interval - (time.monotonic() - started)))
    except KeyboardInterrupt:
        pass

    print("\nReadings by risk         low  elevated  high")
    for machine in machines:
        for faulty in (False, True):
            row = counts[machine.name, faulty]
            if sum(row.values()):
                print(f"{machine.name} {machine.fault if faulty else 'healthy':15s} {row['low']:5d} {row['elevated']:9d} {row['high']:5d}")
    if failed:
        sys.exit(f"{failed} readings were not accepted.")


if __name__ == "__main__":
    main()

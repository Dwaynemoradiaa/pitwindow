import unittest
from engine import ROOT,observe,load_races,samples,score
import json

class ReplayTests(unittest.TestCase):
    def test_future_stops_invisible(self):
        race = {"track":"Hungary","distance":70}
        self.assertEqual(observe(race,[8,19],12),observe(race,[8,13,15],12))
        self.assertEqual(observe(race,[8,19],8)[0],0)

    def test_future_window_and_retirement(self):
        races = {"2024-example":{"track":"Hungary","distance":70,"drivers":{"one":(8,[5])}}}
        labels = [label for _,label in samples(races,[2024])]
        self.assertEqual(labels,[0,1,1,1,0])

    def test_packaged_snapshot(self):
        model = json.loads((ROOT/"data/model.json").read_text())
        races = load_races()
        self.assertEqual(len(races),12)
        test = list(samples(races,[2024]))
        self.assertEqual(len(test),model["test_rows"])
        alerts = [(score(model,x)[0] >= model["threshold"],y) for x,y in test]
        self.assertEqual(sum(a and y for a,y in alerts),model["model"]["true_alerts"])

if __name__ == "__main__":
    unittest.main()

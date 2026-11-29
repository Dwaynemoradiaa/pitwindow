"""Fit logistic regression and tune both alert policies on a later season."""
import json
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, f1_score
from sklearn.preprocessing import StandardScaler
from engine import ROOT, FEATURES, load_races, samples

def dataset(races, years):
    X,y = zip(*samples(races,years))
    return np.array(X),np.array(y)

def tune(y, scores, thresholds):
    return float(max(thresholds,key=lambda t:f1_score(y,scores>=t,zero_division=0)))

def report(y,scores,threshold):
    tn,fp,fn,tp = map(int,confusion_matrix(y,scores>=threshold,labels=[0,1]).ravel())
    return dict(true_alerts=tp,false_alerts=fp,missed_windows=fn,correct_quiet=tn,
                precision=round(tp/max(1,tp+fp),3),recall=round(tp/max(1,tp+fn),3),
                average_precision=round(float(average_precision_score(y,scores)),3))

def train():
    races = load_races()
    X,y = dataset(races,range(2019,2023))
    V,v = dataset(races,[2023])
    T,t = dataset(races,[2024])
    scaler = StandardScaler().fit(X)
    estimator = LogisticRegression(max_iter=500).fit(scaler.transform(X),y)
    def probs(data):
        return estimator.predict_proba(scaler.transform(data))[:,1]
    threshold = tune(v,probs(V),np.arange(.01,.81,.01))
    baseline = tune(v,V[:,0],range(1,55))
    model = dict(features=FEATURES,weights=estimator.coef_[0].tolist(),bias=float(estimator.intercept_[0]),
                 mean=scaler.mean_.tolist(),scale=scaler.scale_.tolist(),threshold=threshold,
                 baseline_age=baseline,train_rows=len(y),validation_rows=len(v),test_rows=len(t),
                 prevalence=round(float(t.mean()),3),model=report(t,probs(T),threshold),
                 baseline=report(t,T[:,0],baseline))
    path = ROOT/"data/model.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(model,indent=2))
    tmp.replace(path)
    print(json.dumps(model["model"],indent=2))
if __name__ == "__main__":
    train()

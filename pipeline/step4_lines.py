"""Step 4: compare line-form classifiers, test the best one, and label every line."""
import os
import pickle
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
from sklearn.metrics import precision_score
from sklearn.metrics import recall_score
from sklearn.metrics import f1_score
from sklearn.metrics import classification_report
from sklearn.metrics import confusion_matrix

work = os.path.expanduser("~/msr2027-work/data")
forms = ["ears", "gherkin", "user_story", "prose_req", "other"]

def load_labels():
    """Combine the two labeled line sheets; the input is the section heading plus the line text."""
    first = pd.read_csv("labels/matthew_lines_500.csv", keep_default_na=False)
    second = pd.read_csv("labels/jake_lines_200.csv", keep_default_na=False)
    keys = pd.read_csv("labels/key_lines_500.csv")
    first = first.merge(keys[["id", "sample_type"]], on="id")
    second["sample_type"] = "random"
    data = pd.concat([first, second], ignore_index=True)
    data["label"] = data["label"].str.strip()
    data["input"] = data["section"] + " " + data["text"]
    print("labeled lines:", len(data))
    print(data["label"].value_counts())
    return data

def split_data(data):
    """Stratified 60/20/20 split into train, validation and test."""
    train, rest = train_test_split(data, test_size=0.4, stratify=data["label"], random_state=2027)
    validation, test = train_test_split(rest, test_size=0.5, stratify=rest["label"], random_state=2027)
    print("train:", len(train), "validation:", len(validation), "test:", len(test))
    return train, validation, test

def make_models():
    """The candidate classifiers, keyed by display name."""
    models = {}
    models["Logistic regression"] = LogisticRegression(C=1, max_iter=1000)
    models["Naive Bayes"] = MultinomialNB()
    models["SVM"] = LinearSVC(random_state=0)
    models["Decision tree"] = DecisionTreeClassifier(random_state=0)
    models["Random forest"] = RandomForestClassifier(random_state=0)
    return models

def compare_models(models, train, validation):
    """Fit each model on TF-IDF of the train lines and score it on the validation lines."""
    vectorizer = TfidfVectorizer()
    x_train = vectorizer.fit_transform(train["input"])
    x_validation = vectorizer.transform(validation["input"])

    rows = []
    for name in models:
        model = models[name]
        model.fit(x_train, train["label"])
        predicted = model.predict(x_validation)
        accuracy = accuracy_score(validation["label"], predicted)
        precision = precision_score(validation["label"], predicted, average="macro", zero_division=0)
        recall = recall_score(validation["label"], predicted, average="macro", zero_division=0)
        f1 = f1_score(validation["label"], predicted, average="macro", zero_division=0)
        rows.append([name, accuracy, precision, recall, f1])

    comparison = pd.DataFrame(rows, columns=["model", "accuracy", "precision", "recall", "f1"])
    comparison = comparison.sort_values("f1", ascending=False)
    comparison.to_csv("results/lines_comparison.csv", index=False)
    print(comparison.round(3))
    return comparison

def test_best_model(models, best, train, validation, test):
    """Refit the best model on train + validation, then report its scores and confusion matrix on the test lines."""
    train_and_validation = pd.concat([train, validation])
    final_vectorizer = TfidfVectorizer()
    x_final = final_vectorizer.fit_transform(train_and_validation["input"])
    final_model = models[best]
    final_model.fit(x_final, train_and_validation["label"])

    x_test = final_vectorizer.transform(test["input"])
    predicted = final_model.predict(x_test)
    print(classification_report(test["label"], predicted, labels=forms, zero_division=0))

    test_scores = pd.DataFrame([[best,
                                 len(test),
                                 accuracy_score(test["label"], predicted),
                                 precision_score(test["label"], predicted, average="macro", zero_division=0),
                                 recall_score(test["label"], predicted, average="macro", zero_division=0),
                                 f1_score(test["label"], predicted, average="macro", zero_division=0)]],
                               columns=["model", "test_lines", "accuracy", "precision", "recall", "f1"])
    test_scores.to_csv("results/lines_test.csv", index=False)
    print(test_scores.round(3))

    matrix = confusion_matrix(test["label"], predicted, labels=forms)
    matrix = pd.DataFrame(matrix, index=forms, columns=forms)
    matrix.to_csv("results/lines_confusion_matrix.csv")
    print(matrix)

    with open(work + "/line_model.pkl", "wb") as f:
        pickle.dump([final_vectorizer, final_model], f)
    return final_vectorizer, final_model

def label_all_lines(final_vectorizer, final_model):
    """Predict the form of every line and save each spec's share of lines per form."""
    counts = []
    for name in sorted(os.listdir(work + "/lines")):
        part = pd.read_parquet(work + "/lines/" + name)
        x = final_vectorizer.transform(part["section"] + " " + part["text"])
        part["form"] = final_model.predict(x)
        counts.append(pd.crosstab(part["file_url_sha16"], part["form"]))
        print(name, len(part))

    counts = pd.concat(counts).fillna(0)
    for form in forms:
        if form not in counts:
            counts[form] = 0
    features = pd.DataFrame(index=counts.index)
    features["n_lines"] = counts[forms].sum(axis=1)
    for form in forms:
        features["share_" + form] = counts[form] / features["n_lines"]
    features = features.reset_index()
    features.to_parquet(work + "/line_features.parquet")
    print(features.describe())

def score_by_sample(data, test, final_vectorizer, final_model):
    """Share of each form in the random and the targeted lines, and test accuracy in each group."""
    predicted = final_model.predict(final_vectorizer.transform(test["input"]))
    correct = pd.Series(predicted == test["label"].to_numpy(), index=test.index)
    groups = pd.crosstab(data["sample_type"], data["label"], normalize="index")
    groups["lines"] = data["sample_type"].value_counts()
    groups["test_lines"] = test["sample_type"].value_counts()
    groups["test_accuracy"] = correct.groupby(test["sample_type"]).mean()
    groups.to_csv("results/lines_by_sample.csv")
    print(groups.round(3))

def main():
    data = load_labels()
    train, validation, test = split_data(data)
    models = make_models()
    comparison = compare_models(models, train, validation)
    best = comparison.iloc[0]["model"]
    print("best on validation:", best)
    final_vectorizer, final_model = test_best_model(models, best, train, validation, test)
    score_by_sample(data, test, final_vectorizer, final_model)
    label_all_lines(final_vectorizer, final_model)

if __name__ == "__main__":
    main()

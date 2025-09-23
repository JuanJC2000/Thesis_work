import pandas as pd  
import numpy as np  
import matplotlib.pyplot as plt  # plotting
import ast  
from sklearn.linear_model import LinearRegression  # linear model
from sklearn.ensemble import RandomForestRegressor  # tree-based regressor
from sklearn.metrics import mean_absolute_error, r2_score  # eval metrics

# Load Data 
df22 = pd.read_csv("sentiment_test_comments_2022_with_sentiment.csv")
df24 = pd.read_csv("sentiment_comments_2024_pokemon_with_sentiment.csv")

# Helper Functions 
def parse_price(val):
    # unify different price formats into a single float (mean if multiple)
    try:
        if isinstance(val, str):
            obj = ast.literal_eval(val)
            if isinstance(obj, dict):
                # average of dict values 
                return np.mean(list(obj.values())) if obj else np.nan
            elif isinstance(obj, list):
                # average of list 
                return np.mean(obj) if obj else np.nan
            else:
                # simple scalar after parsing
                return float(obj)
        elif isinstance(val, (int,float)):
            # already numeric, return as-is
            return val
    except:
        # if anything fails, return none
        return np.nan
    # fallback 
    return np.nan

def extract_pokemon_entities(entity_str):
    # get tokens that look like pokemon entities; relies on entity tag <POKEMON>
    if pd.isna(entity_str):
        return []
    # very simple split (by spaces) and tag check
    return [e for e in str(entity_str).split() if "<POKEMON>" in e or "POKEMON" in e.upper()]

def monthly_meta(df):
    # build per-month, per-pokemon aggregates with mentions/sentiment shares/mean price
    df = df.copy()
    # created_utc is a timestamp
    df["date"] = pd.to_datetime(df["created_utc"], errors="coerce")
    # bucket by month as string (e.g., '2024-06')
    df["month"] = df["date"].dt.to_period("M").astype(str)
    # extract list of pokemon entities from the 'entities' column
    df["pokemon_entities"] = df["entities"].apply(extract_pokemon_entities)
    rows = []
    # rows + loop
    for _, row in df.iterrows():
        for ent in row["pokemon_entities"]:
            rows.append({
                "month": row["month"],
                # remove the tag if present; keep the name part
                "pokemon": ent.replace("<POKEMON>","").strip(),
                "sentiment": row["sentiment"],
                # parse price if column exists; else NaN
                "price": parse_price(row.get("price", np.nan))
            })
    meta = pd.DataFrame(rows)
    if meta.empty:
        #fallback 
        return meta
    # group by month and pokemon to compute counts and sentiment shares
    grouped = meta.groupby(["month","pokemon"]).agg(
        mentions=("sentiment","count"),
        # share of positive labels
        pos_share=("sentiment", lambda x: np.mean([1 if s=="positive" else 0 for s in x])),
        # share of negative labels
        neg_share=("sentiment", lambda x: np.mean([1 if s=="negative" else 0 for s in x])),
        # mean price across rows 
        price=("price","mean")
    ).reset_index()
    return grouped

# Build Meta Information 
# compute monthly aggregates for each year
meta22 = monthly_meta(df22)
meta24 = monthly_meta(df24)

# save incase of recomplie
meta22.to_csv("meta_information_table_2022.csv", index=False)
meta24.to_csv("meta_information_table_2024.csv", index=False)

#Predictive Modeling 
# training only on rows that actually have a price
train = meta22.dropna(subset=["price"])
# simple feature set: how many mentions + sentiment shares
X = train[["mentions","pos_share","neg_share"]]
y = train["price"].values  # target is the mean price

# Linear Regression
linreg = LinearRegression()  
linreg.fit(X,y)  # fit model on training data
pred_lin = linreg.predict(X)  # predictions

# Random Forest
rf = RandomForestRegressor(n_estimators=100, random_state=42) 
rf.fit(X,y)  # train RF on the same features
pred_rf = rf.predict(X)  # predictions

# Metrics
metrics = {
    "LinearRegression": {
        "MAE": mean_absolute_error(y,pred_lin),
        "R2": r2_score(y,pred_lin)
    },
    "RandomForest": {
        "MAE": mean_absolute_error(y,pred_rf),
        "R2": r2_score(y,pred_rf)
    }
}
print(metrics)  # console dump

# Visualization: Scatter (Linear Regression) 
fig, ax = plt.subplots(figsize=(6,6), dpi=150)
ax.scatter(y, pred_lin, alpha=0.5, color="blue", label="Predictions")
ax.plot([y.min(),y.max()], [y.min(),y.max()], "r--", label="Perfect fit")
ax.set_xlabel("Actual Price ($)")
ax.set_ylabel("Predicted Price ($)")
ax.set_title("Linear Regression Predictions (2022 Training Set)")
ax.legend()
plt.tight_layout()
plt.savefig("scatter_linreg.png")  # save plot
plt.close()

# Visualization: MAE per Pokémon

# compute MAE per pokemon using the linear model 
mae_per_pokemon = train.groupby("pokemon").apply(
    lambda g: mean_absolute_error(g["price"], linreg.predict(g[["mentions","pos_share","neg_share"]]))
)
# plot the worst 10 by MAE
mae_per_pokemon.sort_values(ascending=False).head(10).plot(
    kind="bar", figsize=(8,5), color="skyblue", edgecolor="k"
)
plt.ylabel("MAE (USD)")
plt.title("Top 10 Pokémon with Highest Prediction Error (MAE)")
plt.tight_layout()
plt.savefig("mae_top10.png")  # save the bar chart
plt.close()

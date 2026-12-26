import matplotlib.pyplot as plt
import pandas as pd

prices = pd.DataFrame({"fruit": ["apple", "mango", "kiwi"], "price": [3, 5, 2]})
prices.plot.bar(x="fruit", y="price")
plt.tight_layout()
plt.savefig("output/chart.png")
print("Average price:", round(prices["price"].mean(), 2))

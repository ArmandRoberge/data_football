# xG model metrics
Trained on Wyscout (non-penalty shots); Wyscout rows are 5-fold GroupKFold by game_id, StatsBomb rows use a model fit on all Wyscout. Lower is better. Wyscout and StatsBomb are not comparable (definition drift).

| evaluated on     | model                              |   shots |   goals |   log loss |   Brier |
|:-----------------|:-----------------------------------|--------:|--------:|-----------:|--------:|
| Wyscout held-out | logistic (distance, angle, header) |   45287 |    4629 |     0.2811 |  0.0798 |
| Wyscout held-out | gradient boosting (all features)   |   45287 |    4629 |     0.2801 |  0.0798 |
| StatsBomb        | statsbomb_xg                       |    2212 |     200 |     0.2514 |  0.0702 |
| StatsBomb        | logistic (distance, angle, header) |    2212 |     200 |     0.2782 |  0.0772 |
| StatsBomb        | gradient boosting (all features)   |    2212 |     200 |     0.2881 |  0.0801 |

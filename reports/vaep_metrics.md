# VAEP model metrics
xgboost (100 trees, depth 3) trained on Wyscout; Wyscout rows are 5-fold GroupKFold by game_id, StatsBomb rows use a model fit on all Wyscout. Lower is better. Providers are not comparable (definition drift).

| evaluated on     | label    | model                 |   actions |   positives |   log loss |   Brier |
|:-----------------|:---------|:----------------------|----------:|------------:|-----------:|--------:|
| Wyscout held-out | scores   | constant Wyscout rate |   2463999 |       37408 |    0.07864 | 0.01495 |
| Wyscout held-out | scores   | xgboost               |   2463999 |       37408 |    0.06396 | 0.01264 |
| Wyscout held-out | concedes | constant Wyscout rate |   2463999 |       13043 |    0.03302 | 0.00527 |
| Wyscout held-out | concedes | xgboost               |   2463999 |       13043 |    0.02971 | 0.00509 |
| StatsBomb        | scores   | constant Wyscout rate |    190174 |        1834 |    0.05554 | 0.00958 |
| StatsBomb        | scores   | xgboost               |    190174 |        1834 |    0.04545 | 0.00829 |
| StatsBomb        | concedes | constant Wyscout rate |    190174 |         335 |    0.01453 | 0.00177 |
| StatsBomb        | concedes | xgboost               |    190174 |         335 |    0.01251 | 0.00172 |

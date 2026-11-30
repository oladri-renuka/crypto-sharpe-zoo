# Literature: what each paper gives this project

How each source was read:
- **Code**: the authors' public code was read line by line.
- **Abstract**: only the abstract page was read.
- **Known**: standard result, read before this project.

The two 2026 López de Prado papers and the Fabozzi paper are on SSRN,
which blocked automated access on 2026-11-29. Renuka downloaded the PDFs
on 2026-11-30 (`docs/paper/`), and they were then read in full: formula
(22) of the code is equation (4.15) of SSRN 6568702, and the methods of
all three are implemented (docs/03-results.md, section 10).

## Sharpe ratio inference

| Paper | Read | What we use |
| :-- | :-- | :-- |
| López de Prado, Lipton, Zoonekynd (2025), "How to Use the Sharpe Ratio", SSRN 5520741; also listed as JPM 52(6) | Code (github.com/zoonek/2025-sharpe-ratio, commit 6199ecb, no license, so not copied) | SR variance under skewness, kurtosis and AR(1) autocorrelation; PSR; MinTRL; posterior FDR (oFDR); effective number of trials. Our tests reproduce the paper's numbers: sd(SR) 0.329 and 0.214, PSR 0.987 and 0.939, MinTRL 13.029, oFDR 0.306 |
| López de Prado, Porcu, Zoonekynd, Engle (2026), "Signal-to-Noise Ratio Inference under Volatility Clustering and Heavy Tails", SSRN 6568702 | Full text + code (github.com/zoonek/2026-sharpe-ratio, commit 73a9cec) | Eq. (4.15) (formula (22) in the code's `formula_15()`): SR variance under GARCH(1,1), valid when D = 1 - alpha^2 kappa - 2 alpha beta - beta^2 > 0. Section 5: beyond that boundary the second moment has a stable limit and root-n inference fails. Section 6, Theorem 6.2: the fractional ratio SR_p = mu / (E\|R - mu\|^p)^(1/p), 1 < p < 2, restores normal inference; one p for all strategies, below half the smallest tail index; grid p in {1.25, 1.5, 1.75, 2} |
| López de Prado, Porcu (2026), "On the Asymptotic Distribution of the Sharpe Ratio under Weak Dependence and Non-Gaussian Returns", SSRN 6738258 | Full text | Long-run (HAC) covariance of (R - mu, (R - mu)^2) and the delta method, eqs. (4), (7), (10), (11): the Newey-West Sharpe test. Their eq. (9) shows the 2025 skewness-kurtosis formula is a special case under extra closure assumptions |
| Bailey, López de Prado (2012), "The Sharpe Ratio Efficient Frontier", Journal of Risk 15(2) | Known | PSR with the variance at the estimated SR (our primary form) |
| Bailey, López de Prado (2014), "The Deflated Sharpe Ratio", Journal of Portfolio Management 40(5) | Known | Expected maximum SR of K trials; DSR |
| Lo (2002), "The Statistics of Sharpe Ratios", Financial Analysts Journal 58(4) | Known | SR standard errors under serial correlation |
| Mertens (2002), working paper | Known | iid SR variance with skewness and kurtosis |

## Multiple testing and data snooping

| Paper | Read | What we use |
| :-- | :-- | :-- |
| López de Prado, Fabozzi (2026), "The False Discovery Rate in Finance: Identification Failure and Search-Adjusted Estimation", SSRN 6450418 | Full text | Section 7: null probability of the selected strategy after a search, with independent or shared statuses and correlated errors (eqs. 43 to 53), approval thresholds (eq. 49), sensitivity over a model set (eq. 51), and validation updates (eq. 52). Our tests reproduce their Tables 5, 6 and 7. Their Section 6 calibration to published factor statistics is not used: our search is fully recorded |
| López de Prado (2026), "What is the False Discovery Rate in Finance?", SSRN 6543458 | Abstract | Fitted search-adjusted FDR above 80% for published Sharpe ratios |
| Harvey, Liu, Zhu (2016), "...and the Cross-Section of Expected Returns", RFS 29(1) | Abstract | t > 3.0 hurdle for new factors; we report how many pass it as a reference line |
| Benjamini, Hochberg (1995), JRSS B 57(1) | Known | BH false discovery rate |
| Benjamini, Yekutieli (2001), Annals of Statistics 29(4) | Known | FDR under any dependence |
| Holm (1979), Scandinavian Journal of Statistics 6(2) | Known | Family-wise error |
| White (2000), "A Reality Check for Data Snooping", Econometrica 68(5) | Known | Reality Check |
| Hansen (2005), "A Test for Superior Predictive Ability", JBES 23(4) | Known | SPA |
| Romano, Wolf (2005), Econometrica 73(4) | Known | Step-down: which strategies beat zero |
| Storey (2002), JRSS B 64(3) | Known | Share of true nulls pi0 |
| Politis, Romano (1994), JASA 89(428); Politis, White (2004), Econometric Reviews 23(1); Patton, Politis, White (2009) | Known | Stationary bootstrap and its block length (`arch` package) |

## Crypto strategies and survivorship

| Paper | Read | What we use |
| :-- | :-- | :-- |
| Liu, Tsyvinski, Wu (2022), "Common Risk Factors in Cryptocurrency", Journal of Finance 77(2) | Abstract and summaries | Momentum (1 to 4 weeks), volume and volatility factors, $1M size filter |
| Liu, Tsyvinski (2021), "Risks and Returns of Cryptocurrency", RFS 34(6) | Known | Time-series momentum in crypto |
| Moskowitz, Ooi, Pedersen (2012), "Time Series Momentum", JFE 104(2) | Known | Time-series momentum rule |
| Ardia, Guidotti, Kroencke (2024), "Efficient Estimation of Bid-Ask Spreads from Open, High, Low, and Close Prices", JFE | Package code (`bidask` 2.1.0, MIT) | EDGE spread estimator for the cost test |
| Bianchi, Babiak, Dickerson (2022), "Trading Volume and Liquidity Provision in Cryptocurrency Markets", JBF 142 | Abstract | Short-term reversal, stronger in low-volume pairs |
| Jegadeesh, Titman (1993), Journal of Finance 48(1) | Known | Overlapping holding periods |
| Ammann et al. (2022), "Survivorship and Delisting Bias in Cryptocurrency Markets", University of St. Gallen working paper, not refereed (authors include Liebi and Stöckl; full author list not checked) | Abstract | 3,904 coins 2014-2021: survivorship bias 0.93% a year value-weighted, 62.19% equal-weighted; size premium 50% too large on survivors |

## What is new here

- The 2025 and 2026 Sharpe tests have been shown on hedge fund and
  stock returns in the papers. I found no application to a full crypto
  strategy zoo with dead coins.
- Survivorship bias in crypto has been measured for portfolio returns
  and factor premia (Ammann et al.). Here it is measured as extra false
  discoveries in a strategy zoo, after correct inference.

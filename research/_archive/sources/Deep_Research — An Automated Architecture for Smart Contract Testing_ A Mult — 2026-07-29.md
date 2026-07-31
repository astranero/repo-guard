---
title: "An Automated Architecture for Smart Contract Testing: A Multi-Objective CI/CD Pipeline Optimized for Speed and Gas Efficiency"
type: source
created: "2026-07-29T15:20:20.635414"
source: "https://www.preprints.org/manuscript/202604.0768"
word_count: 4593
tags: [research-source, web]
anchor_id: "d6d4ae5a2"
---
## 1. Introduction

Blockchain technology has enabled the development of decentralized applications that operate without centralized control, holding the potential to revolutionize the industry [[1](https://www.preprints.org/manuscript/202604.0768#B1-preprints-207620)]. Smart contracts serve as the engine for these platforms. By enforcing agreements strictly through code, they automate financial transactions on networks like Ethereum. But this automation carries a severe risk: correctness is absolute. Unlike traditional software where patches can easily roll back a database error, smart contract vulnerabilities often result in immediate, irreversible financial loss.

The industry has seen the fallout of poor testing firsthand. Exploits targeting reentrancy flaws, access control gaps, and DeFi logic errors have drained millions. These breaches prove that developers need robust testing methodologies capable of flagging flaws long before a contract hits the mainnet.

Traditional testing simply generates massive test suites to chase coverage metrics. While this works in standard software, applying exhaustive execution inside a continuous integration pipeline creates unacceptable overhead. Add in the reality of blockchain gas costs, and the testing process becomes both incredibly slow and prohibitively expensive.

I built this framework to directly tackle that bottleneck. By combining automated vulnerability detection, structural test suite reduction, and multi-objective optimization, the architecture balances rigorous security with execution speed. Developers get the safety of deep vulnerability scanning without the crushing computational cost.

This paper presents four main contributions. First, I outline a modular testing architecture that slots directly into existing CI/CD pipelines. Second, the framework drastically cuts redundant test combinations by applying the

symmetric test pattern. Third, this research maps out a multi-objective optimization model. By feeding execution data into the NSGA-II algorithm, the system optimizes for fault detection, speed, and gas simultaneously. Finally, I validate this entire pipeline through a functional prototype, proving it cuts testing overhead while strictly obeying economic deployment constraints.

## 3. Threat Modeling and DeFi Attack Vectors

Understanding the evolving Web3 threat landscape is essential to justify this dynamic execution layer. Traditional testing isolates individual functions. Decentralized applications, however, are highly composable; they talk to multiple external protocols at the same time [[17](https://www.preprints.org/manuscript/202604.0768#B17-preprints-207620)]. This composability creates dangerous economic vulnerabilities that standard static analysis completely misses.

### 3.1. Traditional Smart Contract Vulnerabilities

At a basic level, smart contracts suffer from EVM-specific coding flaws. Jiang et al. categorize these into Exception Disorders, Timestamp Dependencies, Freezing Ether, and Dangerous

DelegateCall
implementations [[15](https://www.preprints.org/manuscript/202604.0768#B15-preprints-207620)]. The most destructive of these foundational flaws is Reentrancy, the bug behind the infamous $50 million DAO hack [[16](https://www.preprints.org/manuscript/202604.0768#B16-preprints-207620)]. Reentrancy happens when a vulnerable contract calls out to an attacker’s contract. The attacker then uses a fallback function to recursively drain the victim before the original execution state ever updates [[16](https://www.preprints.org/manuscript/202604.0768#B16-preprints-207620)]. Because these flaws are deterministic, they are the exact targets the AI-Driven Security Gate (Module 1) is built to catch.

### 3.2. The Flash Loan Mechanism

Today, the most prominent threat vector in Web3 is the Flash Loan attack. These are massive, uncollateralized loans borrowed and repaid entirely within a single, atomic transaction [[17](https://www.preprints.org/manuscript/202604.0768#B17-preprints-207620)]. If the borrower doesn’t repay the loan in time, the EVM simply reverts the state, erasing the transaction as if it never happened [[17](https://www.preprints.org/manuscript/202604.0768#B17-preprints-207620),[18](https://www.preprints.org/manuscript/202604.0768#B18-preprints-207620)]. While built for healthy arbitrage, attackers now use flash loans to borrow tens of millions of dollars, exploiting protocol vulnerabilities with absolutely zero personal capital at risk [[18](https://www.preprints.org/manuscript/202604.0768#B18-preprints-207620)].

### 3.3. Price Manipulation and AMM Exploits

Many of these attacks target Automated Market Makers (AMMs) like Uniswap [[17](https://www.preprints.org/manuscript/202604.0768#B17-preprints-207620),[19](https://www.preprints.org/manuscript/202604.0768#B19-preprints-207620)]. Attackers use flash loans to dump massive liquidity into a pool, breaking the mathematical formulas to artificially skew token exchange rates [[19](https://www.preprints.org/manuscript/202604.0768#B19-preprints-207620)]. Look at the 2020 Cheese Bank hack. The attacker borrowed 21,000 ETH to artificially pump the CHEESE token’s price on an AMM [[19](https://www.preprints.org/manuscript/202604.0768#B19-preprints-207620)]. Because Cheese Bank relied on that exact AMM as a price oracle, the attacker used their suddenly “valuable” CHEESE tokens as collateral to steal $3.3 million in stablecoins [[19](https://www.preprints.org/manuscript/202604.0768#B19-preprints-207620)].

### 3.4. Non-Price Flash Loan Attacks

Adversaries don’t just manipulate prices; they increasingly fund zero-day logic exploits with flash loans [[18](https://www.preprints.org/manuscript/202604.0768#B18-preprints-207620)]. They use the borrowed liquidity to force their way past logical preconditions or corrupt contract states [[18](https://www.preprints.org/manuscript/202604.0768#B18-preprints-207620)]. In the Hedgey Finance exploit, the attacker used a flash loan to lock a campaign and gain smart contract token approval [[18](https://www.preprints.org/manuscript/202604.0768#B18-preprints-207620)]. They immediately canceled it for a refund. The contract had a logic flaw and forgot to revoke the token allowance [[18](https://www.preprints.org/manuscript/202604.0768#B18-preprints-207620)]. The attacker then walked away with $2 million [[18](https://www.preprints.org/manuscript/202604.0768#B18-preprints-207620)].

### 3.5. Implications for CI/CD Testing

Isolated unit tests cannot stop multi-contract attack vectors. To actually secure DApps, CI/CD pipelines have to run dynamic, inter-contract scenarios that simulate flash loan liquidity and AMM state corruption [[17](https://www.preprints.org/manuscript/202604.0768#B17-preprints-207620),[19](https://www.preprints.org/manuscript/202604.0768#B19-preprints-207620)]. But spinning up multiple contracts to execute heavy EVM state transitions destroys gas and time budgets. This exact problem necessitates the pattern reduction and gas-aware optimization outlined in Modules 2 and 3.

**Figure 1.** End-to-end workflow of the proposed smart contract testing framework. The pipeline integrates AI-based vulnerability detection, test suite reduction using the

symmetric testing strategy, and multi-objective optimization via the NSGA-II algorithm to improve testing efficiency in CI/CD environments.

**Figure 1.** End-to-end workflow of the proposed smart contract testing framework. The pipeline integrates AI-based vulnerability detection, test suite reduction using the

symmetric testing strategy, and multi-objective optimization via the NSGA-II algorithm to improve testing efficiency in CI/CD environments.

![Image 1: Preprints 207620 g001](https://www.preprints.org/frontend/picture/ms_xml/manuscript/0217bfb5e6c049c0842e424ba9bd2d94/preprints-207620-g001.png)

## 4. Architecture of the Proposed Framework

I propose a Multi-Objective Smart Contract Testing Architecture to fix the standoff between security depth and execution speed. Sitting directly inside a version control pipeline as an automated gatekeeper, it relies on three sequential modules.

### 4.1. Data Flow Between Framework Components

The architecture functions as a strict sequence. First, the pipeline feeds the smart contract source code into the AI vulnerability module. This engine grades the contract’s vulnerability likelihood and spits out specific security rules that require testing.

Those rules drop into the test generation component. It builds an initial pool of candidate test cases to cover the contract’s possible behaviors. Because this pool scales exponentially, the reduction engine steps in. It applies the

symmetric pattern to gut redundant combinations while keeping the critical rule coverage intact.

This slimmed-down test suite is then pushed to the optimization module. Each test is tagged with its estimated fault detection probability, expected runtime, and gas consumption. The NSGA-II algorithm uses these tags as its objective criteria, generating a Pareto-optimal execution plan. The framework picks the best configuration, runs it, and logs the outcomes.

### 4.2. Workflow of the Proposed Framework

The workflow kicks off the moment code is ingested from a developer repository. The AI security module analyzes the static structure using learned representations and extracts the necessary testing rules.

The pipeline generates an initial test batch based on those rules. Rather than letting the test combinations spiral out of control, the system immediately forces them through the

symmetric pattern. This strips away the bloat.

The survivors are then evaluated to estimate their fault detection rates, execution times, and gas costs. The NSGA-II multi-objective evolutionary algorithm takes over, hunting for the absolute best subset and execution order to maximize fault catching without blowing past gas limits. Finally, the CI/CD pipeline executes this heavily optimized suite and reports the results.

### 4.3. Module 1: The Pre-Execution AI-Driven Security Gate

Code has to survive a rigorous pre-execution security gate before it ever compiles into EVM bytecode. Historically, DevOps relied on standard linters and basic static analysis tools here [[9](https://www.preprints.org/manuscript/202604.0768#B9-preprints-207620)]. But because they rely entirely on hardcoded rules, they fail at capturing complex, runtime-dependent paths [[14](https://www.preprints.org/manuscript/202604.0768#B14-preprints-207620)]. They throw high false-positive rates and miss the nuanced logic flaws entirely [[14](https://www.preprints.org/manuscript/202604.0768#B14-preprints-207620)].

I replaced the rule-based approach with a hybrid Deep Learning (DL) architecture to perform semantic vulnerability detection. The gate operates in two steps:

#### 4.3.1. Semantic Embedding Extraction via CodeBERT

Instead of reading flat text, the module uses CodeBERT to pull deep semantic embeddings [[14](https://www.preprints.org/manuscript/202604.0768#B14-preprints-207620)]. The code is tokenized into interpretable units, capping them at 512 tokens to preserve context without computational bloat [[14](https://www.preprints.org/manuscript/202604.0768#B14-preprints-207620)]. CodeBERT reads this bi-directionally to grasp the actual functional intent and relationship of the code blocks [[14](https://www.preprints.org/manuscript/202604.0768#B14-preprints-207620)].

#### 4.3.2. Hybrid Structural and Sequential Feature Engineering

To catch tricky vulnerabilities like reentrancy, these embeddings are pushed through Convolutional Neural Networks (CNNs) paired with Bidirectional Long Short-Term Memory (BiLSTM) networks [[14](https://www.preprints.org/manuscript/202604.0768#B14-preprints-207620)]. The CNNs act as spatial pattern-recognition engines, hunting for risky Solidity constructs like unprotected

call.value
or

delegatecall
commands [[14](https://www.preprints.org/manuscript/202604.0768#B14-preprints-207620)]. The BiLSTM layers handle the sequential flow. By reading the code bidirectionally, they map out temporal dependencies and long-term execution paths [[14](https://www.preprints.org/manuscript/202604.0768#B14-preprints-207620)]. This is crucial for catching exploits that rely on a highly specific sequence of external calls.

If this AI filter flags a high-severity vulnerability, it immediately trips the circuit breaker. The CI/CD pipeline halts, rejects the build, and alerts the developer before a single drop of gas is wasted on dynamic testing.

### 4.4. Module 2: The Test-Suite Reduction Engine

To keep execution speeds viable, the second module tackles structural bloat. Executing full coverage tests guarantees an exponential explosion of test cases as rules are added. Instead, the architecture uses a symmetric test pattern algorithm [[7](https://www.preprints.org/manuscript/202604.0768#B7-preprints-207620),[8](https://www.preprints.org/manuscript/202604.0768#B8-preprints-207620)].

**Algorithm 1:** Pattern-Based Test Suite Reduction
**Input:**

(verification rules), T (Full test suite)

**Output:**

(minimized test suite)

1:

**Procedure** Reduce_Test_Suite(

)

2:

Initialize

3:

Create base test case

where all rules evaluate TRUE

4:

Add

to

5:

**for** each rule

in R**do**

6:

Create test case

7:

Set rule

8:

Set all other rules

9:

Add

to

10:

**end for****return**

This reduction engine builds a minimal verification set using the

symmetric pattern. Rather than forcing the pipeline to churn through the full exponential test space (

), the algorithm only generates

tests: one base test where everything evaluates as true, and k targeted tests where exactly one rule fails. It covers every verification rule while obliterating redundant execution cycles [[7](https://www.preprints.org/manuscript/202604.0768#B7-preprints-207620)].

### 4.5. Module 3: Gas-Aware Dynamic Execution

Blockchain testing costs real money, and the latency is unforgiving [[6](https://www.preprints.org/manuscript/202604.0768#B6-preprints-207620)]. Once the suite is minimized, I run the survivors in a sandboxed EVM. Because maximizing coverage and minimizing gas costs are directly at odds, I use a multi-objective evolutionary algorithm to find the optimal Pareto-front [[6](https://www.preprints.org/manuscript/202604.0768#B6-preprints-207620)].

## 5. Mathematical Formulation and Evolutionary Mechanics of Gas-Aware Resource Allocation

While Module 2 strips out the redundancies, the framework still must prioritize and execute the remaining tests within the Ethereum Virtual Machine’s strict economic limits. Phase 3 operates as a classic constrained optimization problem. The primary objective is to push the Fault Detection Rate (FDR) as high as possible, without letting the gas costs breach the predefined deployment budget.

### 5.1. The Multi-Objective Optimization Problem

I solve this allocation hurdle using a multi-objective genetic algorithm:

**Optimization Objective:**

(1)

**Subject to the Gas Constraint:**

(2)

Here,

is the reduced test suite, and

represents the contract modules. The function

acts as the predicted fault detection rate for a specific test.

is the projected EIP-1559 gas consumption, and B is the hard gas budget. The binary decision variable

dictates whether a test case makes the final cut.

### 5.2. Evolutionary Mechanics: NSGA-II in CI/CD

To lock in the best testing path without getting trapped in local extremes, I utilize the Non-dominated Sorting Genetic Algorithm II (NSGA-II) [[20](https://www.preprints.org/manuscript/202604.0768#B20-preprints-207620)]. It excels at managing populations of potential testing schedules to find the optimal trade-offs [[20](https://www.preprints.org/manuscript/202604.0768#B20-preprints-207620)].

Instead of forcing a single answer, NSGA-II maps out a set of Pareto-optimal solutions where you cannot improve gas reduction without sacrificing fault detection [[20](https://www.preprints.org/manuscript/202604.0768#B20-preprints-207620),[21](https://www.preprints.org/manuscript/202604.0768#B21-preprints-207620)]. First, the non-dominated sorting phase evaluates the initial schedules based on the fitness functions. It sorts individuals into hierarchical fronts to establish dominance [[20](https://www.preprints.org/manuscript/202604.0768#B20-preprints-207620)]. To keep the algorithm from aggressively converging on a narrow slice of solutions, the algorithm applies a crowding distance calculation to gauge spatial density [[21](https://www.preprints.org/manuscript/202604.0768#B21-preprints-207620)].

From there, the system simulates biological evolution. It crosses genes (test cases) from parent schedules to breed new offspring [[20](https://www.preprints.org/manuscript/202604.0768#B20-preprints-207620),[21](https://www.preprints.org/manuscript/202604.0768#B21-preprints-207620)]. A targeted mutation operation injects random variations to explore fresh areas of the search space [[20](https://www.preprints.org/manuscript/202604.0768#B20-preprints-207620),[21](https://www.preprints.org/manuscript/202604.0768#B21-preprints-207620)]. Finally, the offspring are merged with the parent population and sorted again [[21](https://www.preprints.org/manuscript/202604.0768#B21-preprints-207620)]. By relying on an elitist preservation strategy, this ensures top-tier test schedules survive from generation to generation untouched [[21](https://www.preprints.org/manuscript/202604.0768#B21-preprints-207620)].

**Algorithm 2:** Gas-Aware Optimization (NSGA-II)
1:
Initialize population of test schedules

2:
**while** termination condition not met **do**

3:
Evaluate fitness:

4:5:6:7:
Apply crossover

8:
Apply mutation

9:
Select Pareto-optimal individuals

10:
**end whilereturn** optimal test schedule

### 5.3. Hyperparameter Configuration for Web3 Optimization

NSGA-II lives or dies by its hyperparameter tuning [[21](https://www.preprints.org/manuscript/202604.0768#B21-preprints-207620),[22](https://www.preprints.org/manuscript/202604.0768#B22-preprints-207620)]. The algorithm is initialized with a population of 150 to 200 candidate schedules to ensure a healthy genetic pool [[21](https://www.preprints.org/manuscript/202604.0768#B21-preprints-207620),[22](https://www.preprints.org/manuscript/202604.0768#B22-preprints-207620)]. The evolutionary loop is capped at 50 to 100 generations, which is generally where the Pareto solution set stabilizes [[21](https://www.preprints.org/manuscript/202604.0768#B21-preprints-207620),[22](https://www.preprints.org/manuscript/202604.0768#B22-preprints-207620)]. The framework pushes a high crossover probability rate (0.6 to 0.9) to aggressively combine winning test cases, while keeping the mutation probability pinned low at 0.05 [[21](https://www.preprints.org/manuscript/202604.0768#B21-preprints-207620),[22](https://www.preprints.org/manuscript/202604.0768#B22-preprints-207620)]. This introduces just enough randomness without breaking the elite fronts [[21](https://www.preprints.org/manuscript/202604.0768#B21-preprints-207620)].

### 5.4. Computational Complexity Analysis

Let’s look at the actual theoretical overhead of the pipeline.

The AI vulnerability module runs inference over the contract using pretrained models. Its complexity scales roughly linearly with the contract size,

, where n is the token count.

Normally, generating test suites triggers an exponential explosion, scaling at

. Because the pipeline intercepts this with the

symmetric pattern, it forcibly compresses the complexity from

down to a highly manageable

.

Finally, the NSGA-II algorithm runs at

, where M is the number of objectives and N is the population size. By combining the structural reduction with multi-objective routing, the pipeline drastically slashes test executions while reliably covering critical contract behaviors.

## 6. Cross-Chain Adaptability: Layer 2 (L2) Scaling and Gas Economics

Running heavy CI/CD pipelines on Ethereum’s mainnet is financial suicide for most teams. For this framework to matter in modern Web3 development, the dynamic execution layer has to seamlessly adapt to emerging Layer-2 (L2) scaling solutions.

### 6.1. The Volatility of L1 Gas Economics

Ethereum transaction fees are wildly unpredictable, driven by network congestion and computational weight [[24](https://www.preprints.org/manuscript/202604.0768#B24-preprints-207620)]. Look at the blockchain data: the standard deviation on fees is massive, meaning deep security testing can suddenly incur staggering overhead out of nowhere [[24](https://www.preprints.org/manuscript/202604.0768#B24-preprints-207620)].

At the EVM level, data storage makes it worse. Executing a “cold write” (changing a slot from zero to non-zero) burns vastly more gas than simply updating an existing “warm” slot [[23](https://www.preprints.org/manuscript/202604.0768#B23-preprints-207620)]. Fire off too many concurrent cold writes during a test suite, and you inflate gas consumption by 20%, slamming the block limits and causing massive latency spikes [[23](https://www.preprints.org/manuscript/202604.0768#B23-preprints-207620)]. The proposed NSGA-II model actively targets this, prioritizing test schedules that minimize repetitive cold writes and flatten deep nested data structures [[23](https://www.preprints.org/manuscript/202604.0768#B23-preprints-207620)].

### 6.2. The Layer-2 (L2) Paradigm Shift

To escape mainnet gas fees, the industry is migrating heavily to Layer-2 networks like Optimistic Rollups (Arbitrum, Optimism) and ZK Rollups (zkSync) [[25](https://www.preprints.org/manuscript/202604.0768#B25-preprints-207620)]. L2s process transactions off-chain, compress them into proofs, and settle them back on Ethereum [[25](https://www.preprints.org/manuscript/202604.0768#B25-preprints-207620)]. It slashes costs by up to 100x while supercharging throughput [[25](https://www.preprints.org/manuscript/202604.0768#B25-preprints-207620)].

### 6.3. Adapting the CI/CD Pipeline for L2 Rollups

L2s are cheaper, but they introduce totally new architectural mechanics that a CI/CD pipeline cannot ignore, such as 7-day withdrawal delays on Optimistic Rollups [[25](https://www.preprints.org/manuscript/202604.0768#B25-preprints-207620)].

To handle cross-chain deployments, Module 3 dynamically switches its fitness function based on the target network ([Figure 2](https://www.preprints.org/manuscript/202604.0768#preprints-207620-f002)). Instead of using a standard EVM gas formula, it models the dual-cost reality of Rollups: the negligible L2 execution fee plus the heavy L1 data availability fee. By hardcoding L2-specific economics into the genetic algorithm, teams can test DApps across Arbitrum or Base without accidentally torching their budgets during L1 congestion [[24](https://www.preprints.org/manuscript/202604.0768#B24-preprints-207620)].

**Figure 2.** Cross-Chain Adaptability: The optimizer dynamically adjusts the fitness function

to account for Layer-2 specific mechanics (L1 data availability fees + L2 execution computation).

## 7. Experimental Results

### 7.1. Experimental Setup

I tested the framework using a Hardhat local Ethereum environment. I bridged a localized smart contract sandbox directly to a Python-based optimization module. During the run, Hardhat executes the functions, pulls performance metrics (gas and time), and exports them as JSON. Python picks it up, runs the

reduction, and fires off the NSGA-II algorithm to find the optimal testing subset under the gas constraints. I averaged the results across multiple runs to account for baseline variability.

### 7.2. Baseline CI/CD Pipeline

I set up a baseline pipeline without any optimization routing. It simply brute-forced all thirty-two tests in the suite. While this brute-force method obviously achieves high coverage, the computational overhead and simulated blockchain deployment costs were completely unmanageable for agile iteration.

### 7.3. Optimized CI/CD Framework

I then turned on the two-stage optimization. The

strategy stripped out the redundant tests first. The NSGA-II algorithm then took the remaining set and aggressively modeled combinations to hit the predefined gas limits without abandoning the fault detection rate.

### 7.4. Performance Comparison

I ran the optimized framework ten times to ensure the data was stable. The metrics in [Table 1](https://www.preprints.org/manuscript/202604.0768#preprints-207620-t001) speak for themselves. The optimized pipeline absolutely gutted both gas consumption and execution times when compared to the baseline, without compromising the core fault detection rate.

**Table 1.** Performance Comparison Between Baseline CI/CD Pipeline and Proposed Framework.

### 7.5. Performance Improvement Analysis

The efficiency gains are massive. Gas consumption plummeted from 2,315,392 units down to just 163,299 units. Execution time dropped from a sluggish 21,418 milliseconds to a blistering 1,592 milliseconds. Crucially, the fault detection ability barely shifted. This proves definitively that eliminating redundant executions does not have to cost you your security coverage.

**Table 2.** Performance Improvement Achieved by the Proposed Framework.

**Table 2.** Performance Improvement Achieved by the Proposed Framework.

| Performance Metric | Improvement |
| --- | --- |
| Gas Consumption Reduction | 92.95% |
| Execution Time Reduction | 92.56% |
| Fault Detection Retention | 97.8% of baseline |

### 7.6. Result Visualization

The visualizations highlight the stark contrast between the two models. [Figure 3](https://www.preprints.org/manuscript/202604.0768#preprints-207620-f003) and [Figure 4](https://www.preprints.org/manuscript/202604.0768#preprints-207620-f004) show a flatline reduction in both gas usage and runtime overhead. At the same time, the fault detection rate graph ([Figure 5](https://www.preprints.org/manuscript/202604.0768#preprints-207620-f005)) proves that the optimized pipeline stays remarkably consistent run after run.

**Figure 3.** Gas Consumption Comparison between Baseline and Optimized Pipeline.

**Figure 4.** Execution Time Comparison between Baseline and Optimized Pipeline.

**Figure 5.** Fault Detection Rate Stability across Experimental Runs.

### 7.7. Feasibility of Advanced Vulnerability Localization

To make the AI pre-execution gate even sharper, the framework accommodates a Hierarchical Graph Neural Network (HGNN) to pinpoint code-level flaws [[12](https://www.preprints.org/manuscript/202604.0768#B12-preprints-207620)]. Current HGNN models hit F1-scores of 0.91 and can localize vulnerabilities down to the specific function with 77% accuracy [[12](https://www.preprints.org/manuscript/202604.0768#B12-preprints-207620)]. That crushes traditional rule-based analyzers (which hover around 46%), proving that AI-driven static gates are entirely viable in live pipelines [[12](https://www.preprints.org/manuscript/202604.0768#B12-preprints-207620)].

### 7.8. Post-Deployment Anomaly Detection Viability

The architecture does not stop at deployment. It easily links into continuous runtime monitoring via AI-driven Intrusion Detection Systems like BLOCKGPT [[11](https://www.preprints.org/manuscript/202604.0768#B11-preprints-207620)]. These systems can process over 2,200 transactions per second [[11](https://www.preprints.org/manuscript/202604.0768#B11-preprints-207620)]. By wiring the CI/CD pipeline directly to these real-time monitors, developers can trigger automated kill switches the second a live contract acts outside of its tested behavioral bounds [[11](https://www.preprints.org/manuscript/202604.0768#B11-preprints-207620),[13](https://www.preprints.org/manuscript/202604.0768#B13-preprints-207620)].

## 8. Practical Deployment Scenario

This architecture was built to slot effortlessly into modern DevSecOps workflows. Imagine a developer commits new contract code to GitHub.

The submission automatically fires up the CI/CD pipeline. The AI module immediately scans the code, flags risks, and builds testing rules. The framework then uses those rules to generate the candidate test pool.

The

module cuts the fat, and the NSGA-II optimizer sequences the remaining tests to maximize coverage against the team’s preset gas budget. The pipeline executes the finalized suite in Hardhat, logs the data, and kicks the metrics directly to the CI/CD dashboard. The developer gets instant, highly rigorous feedback without bankrupting the testing budget.

## 9. Threats to Validity

It is important to acknowledge the factors that could skew these results.

Internally, the

symmetric pattern relies on the assumption that testing rules operate independently. In highly complex DeFi systems, cross-rule interactions create behavioral dependencies that the simplified testing model might miss.

Externally, I have only evaluated this through a localized sandbox prototype. While the underlying math strongly supports the optimization logic, massive, real-world field tests on sprawling smart contract datasets are needed to cement the findings.

Construct validity heavily relies on how accurately parameters are estimated (like fault detection probability and gas consumption) prior to running the NSGA-II optimizer. In a live environment, network conditions and contract depth will make those estimations harder to lock down.

## 10. Limitations and Future Work

While the architecture works, there is room to grow. First, I need to bridge this prototype across full commercial pipelines like GitHub Actions to test its broader stability.

Second, the AI vulnerability scanner is only as smart as its training data. If the underlying models aren’t trained on the latest Web3 exploits, the pre-execution gate will fail.

Third, the current framework isolates single contracts. I have not fully addressed the chaos of multi-contract interactions in live decentralized finance ecosystems.

Future research will expand the prototype across vast benchmark datasets. I also plan to fold dynamic fuzz testing tools into the mix to aggressively push coverage boundaries.

## 11. Conclusions

The tools used to build the decentralized ecosystem must evolve as fast as the threats attacking it. This paper presented an automated, multi-objective CI/CD framework to stop smart contract testing from crippling deployment speeds. By stacking AI-driven security gates, pattern-based reductions, and mathematically constrained NSGA-II execution, the framework removed the primary bottlenecks choking modern Web3 DevSecOps. Empirical testing confirms the reality: you can run rigorous, deep-security DApp deployments at high speeds without destroying your blockchain economic budgets.

## References

1.   Guruprakash etal. A Framework for Platform-Agnostic Blockchain and IoT Based Insurance System. IEEE Access**2024**, vol. 12, 64079–64102. [[CrossRef](https://doi.org/10.1109/ACCESS.2024.3397059)]
2.   Reyes, A.; Jimeno, M.; Villanueva-Polanco, R. Continuous and Secure Integration Framework for Smart Contracts. Sensors**2023**, vol. 23(no. 1), 541. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Continuous+and+Secure+Integration+Framework+for+Smart+Contracts&author=Reyes,+A.&author=Jimeno,+M.&author=Villanueva-Polanco,+R.&publication_year=2023&journal=Sensors&volume=vol.+23&issue=no.+1&pages=541&doi=10.3390/s23010541&pmid=36617139)] [[CrossRef](https://doi.org/10.3390/s23010541)] [[PubMed](https://www.ncbi.nlm.nih.gov/pubmed/36617139)]
3.   Chattopadhyay, B. C. Secure DevOps in Cloud-Native Systems: Integrating Cyber Intelligence, Blockchain, and AI for Zero-Trust Enterprise Applications. International Journal of Multidisciplinary Research in Science, Engineering, Technology & Management**2025**. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Secure+DevOps+in+Cloud-Native+Systems:+Integrating+Cyber+Intelligence,+Blockchain,+and+AI+for+Zero-Trust+Enterprise+Applications&author=Chattopadhyay,+B.+C.&publication_year=2025&journal=International+Journal+of+Multidisciplinary+Research+in+Science,+Engineering,+Technology+&+Management)]
4.   Saleh, S. M.; Madhavji, N.; Steinbacher, J. Towards a Blockchain-Based CI/CD Framework to Enhance Security in Cloud Environments. In University of Western Ontario & IBM Canada Lab; 2024. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Towards+a+Blockchain-Based+CI/CD+Framework+to+Enhance+Security+in+Cloud+Environments&author=Saleh,+S.+M.&author=Madhavji,+N.&author=Steinbacher,+J.&publication_year=2024)]
5.   Dinh, N.; Hoang, V. T.; Van, B. N.; Huong, T. H.; Hong, H. D. T.; Trung, H. N.; Trung, K. T. Enhancing Smart Contract Security Through DevSecOps: An Adaptive Approach for Vulnerability Detection. IEEE Access**2025**, vol. 13, 159454–159485. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Enhancing+Smart+Contract+Security+Through+DevSecOps:+An+Adaptive+Approach+for+Vulnerability+Detection&author=Dinh,+N.&author=Hoang,+V.+T.&author=Van,+B.+N.&author=Huong,+T.+H.&author=Hong,+H.+D.+T.&author=Trung,+H.+N.&author=Trung,+K.+T.&publication_year=2025&journal=IEEE+Access&volume=vol.+13&pages=159454%E2%80%93159485&doi=10.1109/ACCESS.2025.3606572)] [[CrossRef](https://doi.org/10.1109/ACCESS.2025.3606572)]
6.   Alkhazi, B.; Alipour, A. Multi-objective test selection of smart contract and blockchain applications. PeerJ Computer Science**2023**, vol. 9, e1587. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Multi-objective+test+selection+of+smart+contract+and+blockchain+applications&author=Alkhazi,+B.&author=Alipour,+A.&publication_year=2023&journal=PeerJ+Computer+Science&volume=vol.+9&pages=e1587&doi=10.7717/peerj-cs.1587&pmid=37869450)] [[CrossRef](https://doi.org/10.7717/peerj-cs.1587)] [[PubMed](https://www.ncbi.nlm.nih.gov/pubmed/37869450)]
7.   Górski, T. The k+1 Symmetric Test Pattern for Smart Contracts. Symmetry**2022**, vol. 14(no. 8), 1686. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=The+k+1+Symmetric+Test+Pattern+for+Smart+Contracts&author=G%C3%B3rski,+T.&publication_year=2022&journal=Symmetry&volume=vol.+14&issue=no.+8&pages=1686&doi=10.3390/sym14081686)] [[CrossRef](https://doi.org/10.3390/sym14081686)]
8.   Górski, T. Pattern-Based Test Suite Reduction Method for Smart Contracts. Applied Sciences vol. 15(no. 2), 620, 2025. [[CrossRef](https://doi.org/10.3390/app15020620)]
9.   Poonacha, R. K. Integration of Security Vulnerability Tools and Kubernetes Deployment to Obtain an Enhanced CI/CD Pipeline for a Blockchain Based Decentralized Application (DApp). MSc Research Project, 2024; National College of Ireland. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Integration+of+Security+Vulnerability+Tools+and+Kubernetes+Deployment+to+Obtain+an+Enhanced+CI/CD+Pipeline+for+a+Blockchain+Based+Decentralized+Application+(DApp)&conference=MSc+Research+Project&author=Poonacha,+R.+K.&publication_year=2024)]
10.   Nasar, M. Optimizing Software Quality through Integrated Approaches: Combining Test Case Prioritization, Defect Prediction, and Resource Allocation. International Journal of Scientific Development and Research (IJSDR)**2025**, vol. 10(no. 7). [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Optimizing+Software+Quality+through+Integrated+Approaches:+Combining+Test+Case+Prioritization,+Defect+Prediction,+and+Resource+Allocation&author=Nasar,+M.&publication_year=2025&journal=International+Journal+of+Scientific+Development+and+Research+(IJSDR)&volume=vol.+10&issue=no.+7&doi=10.2139/ssrn.5369207)] [[CrossRef](https://doi.org/10.2139/ssrn.5369207)]
11.   Gai, Y.; Zhou, L.; Qin, K.; Song, D.; Gervais, A. Blockchain Large Language Models. arXiv**2023**, arXiv:2304.12749. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Blockchain+Large+Language+Models&author=Gai,+Y.&author=Zhou,+L.&author=Qin,+K.&author=Song,+D.&author=Gervais,+A.&publication_year=2023&journal=arXiv&pmid=41363103)] [[PubMed](https://www.ncbi.nlm.nih.gov/pubmed/41363103)]
12.   Gandhi, S. T. AI-Driven Smart Contract Security: A Deep Learning Approach to Vulnerability Detection. International Journal of Advanced Research in Computer Science & Technology (IJARCST)**2025**, vol. 8(no. 1). [[Google Scholar](https://scholar.google.com/scholar_lookup?title=AI-Driven+Smart+Contract+Security:+A+Deep+Learning+Approach+to+Vulnerability+Detection&author=Gandhi,+S.+T.&publication_year=2025&journal=International+Journal+of+Advanced+Research+in+Computer+Science+&+Technology+(IJARCST)&volume=vol.+8&issue=no.+1)]
13.   Shou, C.; Ke, Y.; Yang, Y.; Su, Q.; Dadosh, O.; Elis, A.; Lee, W. BACKRUNNER: Mitigating Smart Contract Attacks in the Real World. arXiv**2024**, arXiv:2409.06213. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=BACKRUNNER:+Mitigating+Smart+Contract+Attacks+in+the+Real+World&author=Shou,+C.&author=Ke,+Y.&author=Yang,+Y.&author=Su,+Q.&author=Dadosh,+O.&author=Elis,+A.&author=Lee,+W.&publication_year=2024&journal=arXiv&doi=10.48550/arXiv.2409.06213)] [[CrossRef](https://doi.org/10.48550/arXiv.2409.06213)]
14.   Akoshile, A. A.; Jogunola, O.; Hammoudeh, M.; Dargahi, T. A Comparative Analysis of Hybrid Deep Learning Models for Reentrancy Vulnerability Detection in Ethereum Smart Contracts. In Proceedings of the 8th International Conference on Future Networks & Distributed Systems (ICFNDS ’24), 2024; ACM. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=A+Comparative+Analysis+of+Hybrid+Deep+Learning+Models+for+Reentrancy+Vulnerability+Detection+in+Ethereum+Smart+Contracts&conference=Proceedings+of+the+8th+International+Conference+on+Future+Networks+&+Distributed+Systems+(ICFNDS+%E2%80%9924)&author=Akoshile,+A.+A.&author=Jogunola,+O.&author=Hammoudeh,+M.&author=Dargahi,+T.&publication_year=2024)]
15.   Jiang, B.; Liu, Y.; Chan, W. K. ContractFuzzer: Fuzzing Smart Contracts for Vulnerability Detection. In Proceedings of the 33rd ACM/IEEE International Conference on Automated Software Engineering (ASE ’18), 2018; pp. 259–269. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=ContractFuzzer:+Fuzzing+Smart+Contracts+for+Vulnerability+Detection&conference=Proceedings+of+the+33rd+ACM/IEEE+International+Conference+on+Automated+Software+Engineering+(ASE+%E2%80%9918)&author=Jiang,+B.&author=Liu,+Y.&author=Chan,+W.+K.&publication_year=2018&pages=259%E2%80%93269)]
16.   Eshghie, M.; Artho, C.; Gurov, D. Dynamic Vulnerability Detection on Smart Contracts Using Machine Learning. In Proceedings of the 25th International Conference on Evaluation and Assessment in Software Engineering (EASE ’21), 2021; pp. 305–312. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Dynamic+Vulnerability+Detection+on+Smart+Contracts+Using+Machine+Learning&conference=Proceedings+of+the+25th+International+Conference+on+Evaluation+and+Assessment+in+Software+Engineering+(EASE+%E2%80%9921)&author=Eshghie,+M.&author=Artho,+C.&author=Gurov,+D.&publication_year=2021&pages=305%E2%80%93312)]
17.   Qian, P.; Cao, R.; Liu, Z.; Li, W.; Li, M.; Zhang, L.; Xu, Y.; Chen, J.; He, Q. Empirical Review of Smart Contract and DeFi Security: Vulnerability Detection and Automated Repair. arXiv**2023**, arXiv:2309.02391. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Empirical+Review+of+Smart+Contract+and+DeFi+Security:+Vulnerability+Detection+and+Automated+Repair&author=Qian,+P.&author=Cao,+R.&author=Liu,+Z.&author=Li,+W.&author=Li,+M.&author=Zhang,+L.&author=Xu,+Y.&author=Chen,+J.&author=He,+Q.&publication_year=2023&journal=arXiv&doi=10.48550/arXiv.2309.02391)] [[CrossRef](https://doi.org/10.48550/arXiv.2309.02391)]
18.   Alhaidari, A.; Palanisamy, B.; Krishnamurthy, P. Protecting DeFi Platforms against Non-Price Flash Loan Attacks. In Proceedings of the Fifteenth ACM Conference on Data and Application Security and Privacy (CODASPY ’25), 2025. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Protecting+DeFi+Platforms+against+Non-Price+Flash+Loan+Attacks&conference=Proceedings+of+the+Fifteenth+ACM+Conference+on+Data+and+Application+Security+and+Privacy+(CODASPY+%E2%80%9925)&author=Alhaidari,+A.&author=Palanisamy,+B.&author=Krishnamurthy,+P.&publication_year=2025)]
19.   Wu, K. W. Strengthening DeFi Security: A Static Analysis Approach to Flash Loan Vulnerabilities. arXiv**2025**, arXiv:2411.01230v2. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Strengthening+DeFi+Security:+A+Static+Analysis+Approach+to+Flash+Loan+Vulnerabilities&author=Wu,+K.+W.&publication_year=2025&journal=arXiv)]
20.   Shan, J. Design and Application of Global Energy Trade Cross Border E-commerce Optimization Model. EAI Endorsed Transactions on Energy Web**2024**, vol. 11. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Design+and+Application+of+Global+Energy+Trade+Cross+Border+E-commerce+Optimization+Model&author=Shan,+J.&publication_year=2024&journal=EAI+Endorsed+Transactions+on+Energy+Web&volume=vol.+11&doi=10.4108/ew.5172)] [[CrossRef](https://doi.org/10.4108/ew.5172)]
21.   Guler, N. Smart allocation and sizing of fast charging stations: a metaheuristic solution. International Journal of Sustainable Energy**2024**, vol. 43(no. 1). [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Smart+allocation+and+sizing+of+fast+charging+stations:+a+metaheuristic+solution&author=Guler,+N.&publication_year=2024&journal=International+Journal+of+Sustainable+Energy&volume=vol.+43&issue=no.+1&doi=10.1080/14786451.2024.2350970)] [[CrossRef](https://doi.org/10.1080/14786451.2024.2350970)]
22.   Kang, M. Research on Prediction Model and Optimization of Enterprise Material Procurement Management Based on Global Linkage. International Journal of Computational Intelligence Systems**2025**, vol. 18(no. 242). [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Research+on+Prediction+Model+and+Optimization+of+Enterprise+Material+Procurement+Management+Based+on+Global+Linkage&author=Kang,+M.&publication_year=2025&journal=International+Journal+of+Computational+Intelligence+Systems&volume=vol.+18&issue=no.+242&doi=10.1007/s44196-025-01010-3)] [[CrossRef](https://doi.org/10.1007/s44196-025-01010-3)]
23.   Javed, F.; Mangues-Bafalluy, J. Performance Analysis, Lessons Learned and Practical Advice for a 6G Inter-Provider DApp on the Ethereum Blockchain. In Computer Networks; Elsevier, 2025. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Performance+Analysis,+Lessons+Learned+and+Practical+Advice+for+a+6G+Inter-Provider+DApp+on+the+Ethereum+Blockchain&author=Javed,+F.&author=Mangues-Bafalluy,+J.&publication_year=2025)]
24.   Bahurmuz, A. S.; Alyoubi, H. A. Temporal Analysis of Ethereum Blockchain Trends in Transaction Fees and Block Density Over Time. Journal of Current Research in Blockchain**2025**, vol. 2(no. 4), 258–273. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Temporal+Analysis+of+Ethereum+Blockchain+Trends+in+Transaction+Fees+and+Block+Density+Over+Time&author=Bahurmuz,+A.+S.&author=Alyoubi,+H.+A.&publication_year=2025&journal=Journal+of+Current+Research+in+Blockchain&volume=vol.+2&issue=no.+4&pages=258%E2%80%93273&doi=10.47738/jcrb.v2i4.48)] [[CrossRef](https://doi.org/10.47738/jcrb.v2i4.48)]
25.   Wu, J.; Cai, Y. The Paradox of AI Knowledge: A Blockchain-Based Approach to Decentralized Governance in Chinese New Media Industry. Future Internet**2025**, vol. 17(no. 479). [[Google Scholar](https://scholar.google.com/scholar_lookup?title=The+Paradox+of+AI+Knowledge:+A+Blockchain-Based+Approach+to+Decentralized+Governance+in+Chinese+New+Media+Industry&author=Wu,+J.&author=Cai,+Y.&publication_year=2025&journal=Future+Internet&volume=vol.+17&issue=no.+479&doi=10.3390/fi17100479)] [[CrossRef](https://doi.org/10.3390/fi17100479)]

**Figure 2.** Cross-Chain Adaptability: The optimizer dynamically adjusts the fitness function

to account for Layer-2 specific mechanics (L1 data availability fees + L2 execution computation).

![Image 2: Preprints 207620 g002](https://www.preprints.org/frontend/picture/ms_xml/manuscript/0217bfb5e6c049c0842e424ba9bd2d94/preprints-207620-g002.png)

**Figure 3.** Gas Consumption Comparison between Baseline and Optimized Pipeline.

![Image 3: Preprints 207620 g003](https://www.preprints.org/frontend/picture/ms_xml/manuscript/0217bfb5e6c049c0842e424ba9bd2d94/preprints-207620-g003.png)

**Figure 4.** Execution Time Comparison between Baseline and Optimized Pipeline.

![Image 4: Preprints 207620 g004](https://www.preprints.org/frontend/picture/ms_xml/manuscript/0217bfb5e6c049c0842e424ba9bd2d94/preprints-207620-g004.png)

**Figure 5.** Fault Detection Rate Stability across Experimental Runs.

![Image 5: Preprints 207620 g005](https://www.preprints.org/frontend/picture/ms_xml/manuscript/0217bfb5e6c049c0842e424ba9bd2d94/preprints-207620-g005.png)

**Table 1.** Performance Comparison Between Baseline CI/CD Pipeline and Proposed Framework.

| Pipeline Configuration | Gas Consumption | Time (ms) | FDR |
| --- | --- | --- | --- |
| Baseline CI/CD Pipeline | 2,315,392 | 21,418 | 0.90 |
| Proposed Optimized Framework (Avg. of 10 Runs) | 163,299 | 1,592 | 0.88 |

**Disclaimer/Publisher’s Note:** The statements, opinions and data contained in all publications are solely those of the individual author(s) and contributor(s) and not of MDPI and/or the editor(s). MDPI and/or the editor(s) disclaim responsibility for any injury to people or property resulting from any ideas, methods, instructions or products referred to in the content.

© 2026 by the authors. Licensee MDPI, Basel, Switzerland. This article is an open access article distributed under the terms and conditions of the Creative Commons Attribution (CC BY) license ([http://creativecommons.org/licenses/by/4.0/](http://creativecommons.org/licenses/by/4.0/)).

Copyright: This open access article is published under a [Creative Commons CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/), which permit the free download, distribution, and reuse, provided that the author and preprint are cited in any reuse.
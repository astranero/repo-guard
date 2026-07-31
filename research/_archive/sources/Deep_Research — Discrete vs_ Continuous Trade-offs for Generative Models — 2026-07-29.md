---
title: "Discrete vs. Continuous Trade-offs for Generative Models"
type: source
created: "2026-07-29T08:42:38.966931"
source: "https://arxiv.org/html/2412.19114v1"
word_count: 2915
tags: [research-source, web]
anchor_id: "d4517464d"
---
(University of California, Berkeley)

###### Abstract

This work explores the theoretical and practical foundations of denoising diffusion probabilistic models (DDPMs) and score-based generative models, which leverage stochastic processes and Brownian motion to model complex data distributions. These models employ forward and reverse diffusion processes defined through stochastic differential equations (SDEs) to iteratively add and remove noise, enabling high-quality data generation. By analyzing the performance bounds of these models, we demonstrate how score estimation errors propagate through the reverse process and bound the total variation distance using discrete Girsanov transformations, Pinsker’s inequality, and the data processing inequality (DPI) for an information theoretic lens.

## 1 Introduction and Background

### 1.1 Background

Before we start the introduction of our paper, we would like to provide some familiarity/introduction with core concepts relevant to our work, such as Brownian motion and score generative models. Readers familiar with these concepts may proceed directly to Section [1.2](https://arxiv.org/html/2412.19114v1#S1.SS2 "1.2 Introduction ‣ 1 Introduction and Background ‣ Discrete vs. Continuous Trade-offs for Generative Models").

#### 1.1.1 Background on denoising diffusion probabilistic modeling

A denoising diffusion probabilistic model (DDPM) is a type of machine learning model that aims to estimate the underlying distribution of data to generate new similar data that could be found as generated from the same distribution [[1](https://arxiv.org/html/2412.19114v1#bib.bib1)]. They are defined by a forward process which iteratively noises the data distribution, and a reverse process which recovers the original data distribution. The forward process transforms samples from some data distribution, i.e. q, into pure noise. The forward process is typically defined as:

d\tilde{X}=-\tilde{X_{t}}dt+\sqrt{2}dB_{t},\tilde{X_{0}}\sim{q}(1)

The reverse process involves sampling the outputs of the forward process in order to transform the noise samples into the distribution sampled from q. The equation is:

d\bar{X}^{\leftarrow}_{T-t}=\{\bar{X}^{\leftarrow}_{T-t}+2\nabla\ln q_{T-t}(%
\bar{X}^{\leftarrow}_{T-t})\}dt+\sqrt{2}dB_{t}(2)

Where \nabla\ln q_{t} is the score function for q_{t}[[2](https://arxiv.org/html/2412.19114v1#bib.bib2)].

Since q and thus q_{t} are not explicitly known, the score function is typically estimated using a neural network based on samples. For this report, we will assume that there is a method to estimate the score with an error bound \mathbb{E}[\|s_{t}-\nabla\ln q_{t}\|^{2}]\leq\epsilon_{score}^{2}, where s_{t} is the estimated score. Similarly, since q_{T} is not explicitly known, we can take advantage of the fact that q_{T}\approx\gamma^{d} and initialize the algorithm at X_{0}^{\leftarrow}\sim\gamma^{d}, or from pure noise. The DDPM algorithm and subsequent diffusion models implement a discrete version of this score-matching algorithm. More precisely,

\displaystyle\bar{X}^{\leftarrow}_{T-(k+1)h}=e^{h}\bar{X}^{\leftarrow}_{kh}+2s%
_{T-kh}(\bar{X}^{\leftarrow}_{T-kh})(e^{h}-1)+g,g\sim N(0,e^{2h}-1)(3)

#### 1.1.2 Score Generative Models

In particular, a score generative model does not try to model the data distribution, q, but instead, the score function, which is defined as the gradient of the log probability density using SDEs (stochastic differential equations):

\nabla_{x}\log(q(x))(4)

In its de-noising process, it tries to estimate the score matching function instead of minimizing the \mathcal{KL} divergence between the predicted distribution and q[[3](https://arxiv.org/html/2412.19114v1#bib.bib3)]. Diffusion models, as shown in [[4](https://arxiv.org/html/2412.19114v1#bib.bib4)], surpass GANs in generating high-quality samples, particularly in image synthesis tasks.

#### 1.1.3 TVD and W_{2} Distances

When comparing probability distributions in the context of generative models, two key metrics are often employed: the Total Variation Distance (TVD) and the Wasserstein-2 (W_{2}) distance.

##### Total Variation Distance (TVD).

For two probability measures P and Q, the total variation distance is defined by

\displaystyle TV(P,Q)\;=\;\sup_{A}\,\bigl{|}\,P(A)\;-\;Q(A)\bigr{|}\;=\;\tfrac%
{1}{2}\,\|P-Q\|_{1}.(5)

This captures the maximum difference in the probabilities assigned by P and Q to any measurable event A; equivalently, the factor \tfrac{1}{2} ensures TV(\cdot,\cdot) stays in [0,1].

##### Wasserstein-2 Distance (W_{2}).

Also called the 2nd-order Wasserstein or optimal transport distance, W_{2} is defined for distributions P and Q over \mathbb{R}^{d} as

\displaystyle W_{2}(P,Q)\;=\;\biggl{(}\,\inf_{\pi\in\Gamma(P,Q)}\,\mathbb{E}_{%
(x,y)\sim\pi}\bigl{[}\|\,x-y\,\|^{2}\bigr{]}\biggr{)}^{\!\tfrac{1}{2}},(6)

where \Gamma(P,Q) is the set of joint measures on \mathbb{R}^{d}\times\mathbb{R}^{d} whose marginals are P and Q, respectively. Unlike TVD, W_{2} incorporates the geometry of the underlying space and quantifies how much “work” or “effort” is required to transport one distribution into the other.

#### 1.1.4 Brownian Motion

From the equations above, (B_{t})_{t\geq 0} is the standard motion for Brownian motion in \mathbb{R}^{d}. Brownian motion is defined as a stochastic process that models the random movement of particles in a fluid. It is often characterized by continuous random trajectories with independent and normally distributed increments over time. Score-generative models generate data by modeling a noising process and then learning to de-noise it (as described above) with the forward and reverse processes. These equations are often formalized as stochastic differential equations (SDEs) that are inspired by Brownian motion [[5](https://arxiv.org/html/2412.19114v1#bib.bib5)]. Brownian motion describes a natural framework for modeling the continuous addition of noise to data, which, in turn, helps to generate and model complex data distributions. From the equations in the generative model, b_{t} represents the drift term that is approximated using the score function, and \sigma_{t} controls the rate of diffusion.

### 1.2 Introduction

Practically, score generative models have had considerable success, starting with the DDPM [[1](https://arxiv.org/html/2412.19114v1#bib.bib1)] paper in 2020. However, until [[2](https://arxiv.org/html/2412.19114v1#bib.bib2)], there wasn’t a definitive bound on how well score generative models capture the true score matching process described earlier.

For P_{T} being the law of the SGM reverse process initialized at \gamma^{d}, the standard isotropic gaussian and using the estimated score, and Q_{T} being the law of the reverse OU process initialized at the fully noised point q_{T} and with score \nabla\log q_{t}, we want to bound the difference between these two probability distributions. This can be done using total variation distance.

To bound Total Variation Distance, we start with the data processing inequality (DPI)[[6](https://arxiv.org/html/2412.19114v1#bib.bib6)]:

\displaystyle TV(P_{T},Q_{T})\displaystyle\leq TV(P_{T},P_{T}^{q_{T}})+TV(P_{T}^{Q_{T}},Q_{T}^{\leftarrow})(7)
\displaystyle\leq TV(q_{T},\gamma^{d})+TV(P_{T}^{Q_{T}},Q_{T}^{\leftarrow})(8)

Pinsker’s inequality[[7](https://arxiv.org/html/2412.19114v1#bib.bib7)] says:

\displaystyle TV(P_{T}^{Q_{T}},Q_{T}^{\leftarrow})^{2}\displaystyle\leq{\frac{1}{2}\mathcal{KL}(P_{T}^{Q_{T}}\|Q_{T}^{\leftarrow})}.(9)

We have that P_{T}^{Q_{T}}=P(X) and Q_{T}^{\leftarrow}=Q(X), where:

P:=\text{law of SGM algo initialized at fully noised point }q_{T},\text{ law %
of $P_{t}^{Q_{t}}$, with }S_{kh}{\theta}.

Q:=\text{law of the reverse process with }\nabla\log q_{kh}\text{ (true score)}

By Discrete Girsanov and the \mathcal{KL} formula proved in [1.3](https://arxiv.org/html/2412.19114v1#S1.SS3 "1.3 Proof of Girsanov’s Discrete theorem ‣ 1 Introduction and Background ‣ Discrete vs. Continuous Trade-offs for Generative Models"):

\displaystyle\mathcal{KL}\left(P(X)\|Q(X)\right)\displaystyle=\mathbb{E}_{P(x)}\left[\frac{1}{4}\sum_{k=0}^{N-1}{h}\|S_{kh}(%
\theta)-\nabla\log q_{kh}\|_{2}^{2}\right](10)
\displaystyle=O\left(T\epsilon_{\text{score}}^{2}\right)(11)

as \|S_{kh}(\theta)-\nabla\log q_{kh}\|_{2}\leq\epsilon_{\text{score}}\implies\|S%
_{kh}(\theta)-\nabla\log q_{kh}\|_{2}^{2}\leq\epsilon_{\text{score}}^{2}.

Thus, taking the \sqrt{\cdot} of both sides of ([9](https://arxiv.org/html/2412.19114v1#S1.E9 "In 1.2 Introduction ‣ 1 Introduction and Background ‣ Discrete vs. Continuous Trade-offs for Generative Models")), we get that:

\displaystyle TV(P_{T}^{Q_{T}},Q_{T}^{\leftarrow})\leq O\left(\sqrt{T}\cdot%
\epsilon_{\text{score}}\right).(12)

For the forward OU process, we know that it’s stationary distribution is \gamma^{d}, moreover it converges to \gamma^{d} exponentially fast in time[[8](https://arxiv.org/html/2412.19114v1#bib.bib8)]:

\displaystyle W_{2}(q_{t},\gamma^{d})\leq e^{-t}W_{2}(q,\gamma^{d})(13)

Where q_{T}=\text{law}(X_{t}).

Talgrand’s inequality[[9](https://arxiv.org/html/2412.19114v1#bib.bib9)] for the Gaussian measure \gamma^{d} states that W_{2}(q,\gamma^{d})\leq\sqrt{2KL(q\|\gamma^{d})}, and W_{2}(q_{T},\gamma^{d})\leq e^{-T}\sqrt{2KL(q\|\gamma^{d})}.

Since the reverse process also has a drift that is close to the OU drift, as T\rightarrow\infty,q_{T-\tau} approaches \gamma^{d}, making \nabla\ln q_{T-\tau}(x)\approx-x. Thus, the reverse process closely resembles another stable OU-type process. Since the initial distributions differ by at most W_{2}(q_{T},\gamma^{d}), W_{2}(q,p_{T})\lesssim W_{2}(q+T,\gamma^{d}).

Thus, we can show that W_{2}(q,p_{T})\leq Ce^{-T}\sqrt{\mathcal{KL}(q\|\gamma^{d})}. Working under the Gaussian measure we can show that TV(q,p_{T})\leq W_{2}(q,p_{T}), and thus:

\displaystyle TV(q,p_{T})\leq O\left(e^{-T}\sqrt{\mathcal{KL}(q\|\gamma^{d})}\right)(14)

Which is what we want to bound.

Thus, combining this with the previous result, we find the bound for the overall error of the score-matching algorithm and the true reverse process.

\displaystyle TV(P_{T},Q_{T})\leq O\left(\sqrt{T}\epsilon_{score}+e^{-T}\sqrt{%
\mathcal{KL}(q\|\gamma^{d})}\right)(15)

#### 1.2.1 Analysis Approach

We directly analyze the discrete definition of score matching models by first deriving a discrete analog to Girsanov’s theorem [[10](https://arxiv.org/html/2412.19114v1#bib.bib10)], and then bounding the error in the Denoising Diffusion Probabilistic Models framework (DDPM) [[3](https://arxiv.org/html/2412.19114v1#bib.bib3)] using discrete Girsanov to bound the error due to the score estimation error, and bounding the initialization error due to initializing at an isotropic gaussian.

#### 1.2.2 Statement of Girsanov’s Theorem

Here we introduce the concept of Girsanov’s Theorem, which is core to our paper. Girsanov’s theorem is a result in stochastic calculus that describes how the measure associated with a stochastic process changes when the drift term of a Brownian motion is altered. At its core, Girsanov’s Theorem provides a framework for relating two probability measures under a change of drift, which is particularly useful in the context of stochastic differential equations (SDEs). The relationship between stochastic interpolants and Girsanov’s theorem is particularly useful for understanding changes in drift [[11](https://arxiv.org/html/2412.19114v1#bib.bib11)]. Girsanov’s Theorem states that there exists a new measure \mathbb{Q}, absolutely continuous with respect to \mathbb{P}, under which the process X_{t} becomes a standard Brownian motion. The relationship between the two measures \mathbb{P} and \mathbb{Q} is given by the Radon-Nikodym derivative:

\frac{d\mathbb{Q}}{d\mathbb{P}}\Bigg{|}_{\mathcal{F}_{t}}=\exp\left(-\int_{0}^%
{t}\mu_{s}\,dW_{s}-\frac{1}{2}\int_{0}^{t}\|\mu_{s}\|^{2}\,ds\right),

where \mathcal{F}_{t} is the natural filtration up to time t, \mu_{s} is the drift term, and W_{t} is the original Brownian motion under measure \mathbb{P}.

### 1.3 Proof of Girsanov’s Discrete theorem

1.   (1)x_{(k+1)h}=x_{kh}+h\cdot b_{kh}\left(x_{kh}\right)+\sqrt{2h}g_{kh}. 
2.   (2)x_{(k+1)h}=x_{kh}+hb_{kh}^{\prime}\left(x_{kh}\right)+\sqrt{2h}\tilde{g}_{kh}, 

b_{kh}\left(x_{kh}\right),b_{kh}^{\prime}\left(x_{kh}\right) are any two functions \tilde{g}_{kh},g_{kh}\sim N\left(0,I_{d}\right) 

Say we have trajectory X=\left(x_{0},x_{h},x_{2h},\cdots x_{Nh}\right)

Under process (1), the likelihood of X is:

P(x)=\prod_{k=0}^{N-1}\exp\left(-\frac{\|x_{(k+1)h}-(x_{kh}+hb_{kh}(x_{kh}))\|%
^{2}}{4h}\right)

Under process (2), the likelihood of X is:

Q(x)=\prod_{k=0}^{N-1}\exp\left(-\frac{\|x_{(k+1)h}-(x_{kh}+hb_{kh}^{\prime}(x%
_{kh}))\|^{2}}{4h}\right)

We aim to quantify the difference between the distributions P(X) and Q(X). The most natural way for us to do so is via using the \mathcal{KL} Divergence:

\displaystyle\mathcal{\mathcal{KL}}(P(X)\|Q(X))=\mathbb{E}_{P(X)}\left[\log%
\frac{P(x)}{Q(x)}\right](16)

Define b_{kh}=b_{kh}(X_{kh}) and b_{kh}^{\prime}=b_{kh}^{\prime}(X_{kh}).

Define \Delta_{k}=X_{{(k+1)}h}-X_{kh}.

Define \Delta_{b}=b_{kh}-b^{\prime}_{kh}

\displaystyle\frac{P(X)}{Q(X)}=\prod_{k=0}^{N-1}\exp\left(-\frac{1}{4h}\|%
\Delta_{k}-hb_{kh}\|^{2}-\|\Delta_{k}-kb_{kh}^{\prime}\|^{2}\right)(17)

\displaystyle d_{1}\triangleq\|\Delta_{k}-hb_{kh}\|^{2}\displaystyle=\|\Delta_{k}\|^{2}-2h\langle\Delta_{k},b_{kh}\rangle+h^{2}\|b_{%
kh}\|^{2}(18)
\displaystyle d_{2}\triangleq\|\Delta_{k}-hb_{kh}^{\prime}\|^{2}\displaystyle=\|\Delta_{k}\|^{2}-2h\langle\Delta_{k},b_{kh}^{\prime}\rangle+h^%
{2}\|b_{kh}^{\prime}\|^{2}(19)
\displaystyle d_{1}-d_{2}=h^{2}\|b_{kh}\|^{2}\displaystyle-h^{2}\|b_{kh}^{\prime}\|^{2}-2h\langle\Delta_{k},b_{kh}\rangle-%
\langle\Delta_{k},b_{kh}^{\prime}\rangle(20)

Thus:

\displaystyle\frac{P(X)}{Q(X)}=\prod_{k=0}^{N-1}\exp\left(\frac{-1}{4h}\left[h%
^{2}\|b_{kh}\|^{2}-h^{2}\|b_{kh}^{\prime}\|^{2}-2h\langle\Delta_{k},\Delta_{b}%
\rangle\right]\right)(21)

Let \Delta_{k}=hb_{kh}^{\prime}+\sqrt{2h}g_{kh}. = X_{{(k+1)}h}-X_{kh}\ \boxed{\ast}\text{ under process (2)}:

\displaystyle h^{2}\|b_{kh}\|^{2}\displaystyle-h^{2}\|b_{kh}^{\prime}\|^{2}-2h\langle hb_{kh}^{\prime},b_{kh}-b%
_{kh}^{\prime}\rangle(22)
\displaystyle h^{2}\langle b_{kh}+b_{kh}^{\prime}-2b_{kh}^{\prime},b_{kh}-b_{%
kh}^{\prime}\rangle(23)
\displaystyle=h^{2}\|b_{kh}-b_{kh}^{\prime}\|(24)
\displaystyle=h^{2}\|\Delta_{b}\|(25)

\displaystyle\frac{P(X)}{Q(X)}\displaystyle=\prod_{k=0}^{N-1}\exp\left(-\frac{1}{4h}\left[h^{2}\|\Delta_{b}%
\|^{2}-2h\sqrt{2}\langle\sqrt{h}g_{kh},\Delta_{b}\rangle\right]\right)(26)
\displaystyle=\exp\left(-\frac{1}{4}\sum_{k=0}^{N-1}h\|\Delta_{b}\|^{2}+\frac{%
\sqrt{2}}{2}\sum_{k=0}^{N-1}\langle\sqrt{h}\tilde{g}_{kh},\Delta_{b}\rangle\right)(27)

setting processes (1), (2) equal, X_{kh}+hb_{kh}+\sqrt{2h}g_{kh}=X_{kh}+hb_{kh}^{\prime}+\sqrt{2h}\tilde{g}_{kh}.

\displaystyle\sqrt{h}\tilde{g}_{hh}=\frac{1}{\sqrt{2}}h(\Delta_{b})+\sqrt{h}g_%
{kh}(28)

\displaystyle\frac{P(X)}{Q(X)}\displaystyle=\exp\left(\sum^{N-1}_{k=0}\left[-\frac{1}{4}h\|\Delta_{b}\|^{2}+%
\frac{1}{\sqrt{2}}\langle\frac{1}{\sqrt{2}}h\Delta_{b},\Delta_{b}\rangle+\frac%
{1}{\sqrt{2}}\langle\sqrt{h}g_{kh},\Delta_{b}\rangle\right]\right)(29)
\displaystyle=\exp\left(-\frac{1}{4}\sum^{N-1}_{k=0}h\|\Delta_{b}\|^{2}+\frac{%
1}{\sqrt{2}}\sum^{N-1}_{k=0}\langle\sqrt{h}g_{kh},\Delta_{b}\rangle\right)(30)

Note that Discrete Girsanov is usually written as the reciprocal \frac{Q(X)}{P(X)}. 

We reciprocate later between ([39](https://arxiv.org/html/2412.19114v1#S1.E39 "In 1.3 Proof of Girsanov’s Discrete theorem ‣ 1 Introduction and Background ‣ Discrete vs. Continuous Trade-offs for Generative Models")) and ([38](https://arxiv.org/html/2412.19114v1#S1.E38 "In 1.3 Proof of Girsanov’s Discrete theorem ‣ 1 Introduction and Background ‣ Discrete vs. Continuous Trade-offs for Generative Models")).

\displaystyle\mathcal{KL}(P(X)\|Q(X))\displaystyle=\mathbb{E}\left[\log\frac{P(X)}{Q(X)}\right](31)
\displaystyle=\mathbb{E}\left[\frac{1}{4}\sum^{N-1}_{k=0}h\|b_{kh}-b^{\prime}_%
{kh}\|^{2}+\frac{1}{\sqrt{2}}\sum_{k=0}^{N-1}\sum_{h=0}^{N-1}\cancelto{0}{%
\langle\sqrt{h}g_{kh},b_{kh}-b_{kh}^{\prime}\rangle}\quad\right](32)
\displaystyle\mathcal{KL}(P(X)\|Q(X))\displaystyle=\mathbb{E}_{P(X)}\left[\frac{1}{4}\sum^{N-1}_{k=0}h\|b_{kh}-b^{%
\prime}_{kh}\|^{2}\right](33)

This discrete version of Girsanov’s theorem offers a pivotal link between continuous stochastic calculus and discrete-time simulations – it allows us to rigorously bound how deviations in the drift at each discrete timestep accumulate into global errors, ensuring stability and theoretical guarantees – which is essential for algorithms like DDPMs.

From an information-theoretic viewpoint, the discrete Girsanov bound indicates how many “bits” are required to distinguish or measure a drift mismatch at each timestep, thereby ensuring that the global KL divergence across the entire process remains bounded. By linking drift differences to this bit cost, we gain a clearer picture of how small local changes – in drift estimates – can accumulate into large divergences if not carefully controlled.

![Image 1: Refer to caption](https://arxiv.org/html/2412.19114v1/extracted/6087438/images/empirical_kl.png)

Figure 1: Here we see that the \mathcal{KL} divergence is clearly linear over time

Typically, Girsanov’s says that P-Brownian motion B_{t} can be modified to Q-Brownian motion by suitably changing the drift. Specifically:

\tilde{B}_{t}=B_{t}+\int_{0}^{t}\gamma_{s}\,\mathrm{d}s

for drift \gamma_{s}.

Consider a process x_{t} evolving under two measures P and Q. Under P, we have the equivalent SDE:

\displaystyle dx_{t}=b_{t}\,dt+\sqrt{2}\,dB_{t},(34)

where B_{t} is a Brownian motion under P and b_{t} is the drift under P.

Under Q, the same process evolves as:

\displaystyle dx_{t}=b_{t}^{\prime}\,dt+\sqrt{2}\,d\tilde{B}_{t},(35)

where \tilde{B}_{t} is a Brownian motion under Q and b_{t}^{\prime} is the drift under Q.

Define

\displaystyle\gamma_{t}=\frac{b_{t}-b_{t}^{\prime}}{\sqrt{2}}.(36)

Then we can write

\displaystyle d\tilde{B}_{t}=dB_{t}+\gamma_{t}\,dt.(37)

Girsanov’s theorem says that the Radon–Nikodym derivative[[12](https://arxiv.org/html/2412.19114v1#bib.bib12)] gives the change of measure from P to Q:

\displaystyle\frac{dQ}{dP}=\exp\left(-\int_{0}^{T}\gamma_{s}\,dB_{s}-\tfrac{1}%
{2}\int_{0}^{T}\gamma_{s}^{2}\,ds\right).(38)

Inverting this relationship and sub’ing in eq. ([36](https://arxiv.org/html/2412.19114v1#S1.E36 "In 1.3 Proof of Girsanov’s Discrete theorem ‣ 1 Introduction and Background ‣ Discrete vs. Continuous Trade-offs for Generative Models")) for \gamma_{s}, we get:

\displaystyle\frac{dP}{dQ}\displaystyle=\exp\left(\frac{1}{\sqrt{2}}\int_{0}^{T}(b_{s}-b_{s}^{\prime})\,%
d{B}_{s}+\frac{1}{4}\int_{0}^{T}(b_{s}-b_{s}^{\prime})^{2}\,ds\right)(39)
\displaystyle=\exp\left(\frac{1}{\sqrt{2}}\sum_{k=0}^{N-1}\langle\sqrt{h}g_{kh%
},b_{t}-b_{t}^{\prime}\rangle+\frac{1}{4}\sum_{k=0}^{N-1}\|b_{t}-b_{t}^{\prime%
}\|^{2}\cdot h\right).(40)

This is precisely the relationship we aimed to prove.

![Image 2: Refer to caption](https://arxiv.org/html/2412.19114v1/extracted/6087438/images/sample_trajectories.png)

Figure 2: Sample Trajectories

Note that when strongly convex, all converge to the same point so there’s an error correction aspect where you can take too large or too small which is inverse poly.

### 1.4 Implementation & Results

For our experiment, we simulate an OU process with the forward and reverse processes with what we expect and what we simulate, which we use to show the significance of the discrete Girsanov Theorem here.

1.   1.Define a true forward OU process that evolves from some initial data. We generate data from the distribution using the function y=x. 
2.   2.From the noising equations from above, we create a noised version of the data by simulating the forward process to time T. 
3.   3.

Define two reverse processes:

    *   •The correct reverse process (what we expect from ground truth). 
    *   •The estimated reverse process (with an estimated score that has some error). 

We will then:

*   •Simulate sample paths from both the correct and approximate reverse processes starting from the final noised distribution. 
*   •Compare the denoised outputs \tilde{y} to the original data y. 
*   •Plot the original data, the noised version, and the denoised versions. 
*   •Plot the errors and estimate the \mathcal{KL} divergence between the two distributions using the discrete Girsanov formula derived in the paper. 

![Image 3: Refer to caption](https://arxiv.org/html/2412.19114v1/extracted/6087438/images/trajs.png)

Figure 3: Forward and Reverse Trajectories from original q to q_{T}

![Image 4: Refer to caption](https://arxiv.org/html/2412.19114v1/extracted/6087438/images/reconstruction.png)

Figure 4: Original Distribution vs. Recovered Distribution of Data

![Image 5: Refer to caption](https://arxiv.org/html/2412.19114v1/extracted/6087438/images/cum_kl.png)

Figure 5: Here we see how drift mismatches contribute to global errors via the Cumulative \mathcal{KL} Divergence Plot, as demonstrated by eq. ([39](https://arxiv.org/html/2412.19114v1#S1.E39 "In 1.3 Proof of Girsanov’s Discrete theorem ‣ 1 Introduction and Background ‣ Discrete vs. Continuous Trade-offs for Generative Models"))

![Image 6: Refer to caption](https://arxiv.org/html/2412.19114v1/extracted/6087438/images/mse.png)

Figure 6: Brownian Motion Approximation Drift across time with \mathcal{KL} Divergence

These results show the significance of the data distribution we generated from the process above – specifically they highlight the accuracy of the discrete Girsanov estimates in recovering the original data distribution – where we first plot the original and reverse trajectories (as seen in Figure [3](https://arxiv.org/html/2412.19114v1#S1.F3 "Figure 3 ‣ 1.4 Implementation & Results ‣ 1 Introduction and Background ‣ Discrete vs. Continuous Trade-offs for Generative Models")). We see using the discrete Girsanov estimates that we are able to estimate the original q distribution well, as seen in Figure [4](https://arxiv.org/html/2412.19114v1#S1.F4 "Figure 4 ‣ 1.4 Implementation & Results ‣ 1 Introduction and Background ‣ Discrete vs. Continuous Trade-offs for Generative Models"). Figures [5](https://arxiv.org/html/2412.19114v1#S1.F5 "Figure 5 ‣ 1.4 Implementation & Results ‣ 1 Introduction and Background ‣ Discrete vs. Continuous Trade-offs for Generative Models") and [6](https://arxiv.org/html/2412.19114v1#S1.F6 "Figure 6 ‣ 1.4 Implementation & Results ‣ 1 Introduction and Background ‣ Discrete vs. Continuous Trade-offs for Generative Models") display the errors for the \mathcal{KL} divergence and Brownian motion, which both represent low errors/KL, meaning our discrete Girsanov representation estimates the distribution well.

### 1.5 Benefits & Drawbacks between Discrete and Continuous Methods

Table 1: Comparison of Discrete & Continuous Stochastic Models

In many cases, discrete approximations can serve as a bridge to their continuous counterparts, allowing insights and results from discrete-time settings to be refined and extended into continuous-time frameworks. Discrete versions are often easier to implement computationally, providing practitioners with finer control over numerical stability, step-size selection, and algorithmic design. This level of control can facilitate rapid experimentation, debugging, and the integration of techniques like adaptive step sizing or variance reduction strategies that might be less straightforward in purely continuous formulations. Conversely, continuous-time models, while theoretically elegant and rich in analytical tools, may be more challenging to simulate directly, often requiring specialized solvers or sophisticated approximations. Thus, the discrete analogs not only approximate their continuous counterparts but can also offer practical advantages and a more flexible platform for testing, refinement, and exploration before passing to the continuous case – in the limit.

While Brownian motion is inherently continuous, score matching is a discrete process (due to DDPM being a discrete algorithm) and as such, discretization works very well giving not only a more tractable solution but also a more efficient one. Thus we are able to tackle a series of problems that we otherwise could not.

### 1.6 Conclusion

In this paper, we explored several of the computational trade-offs between discrete and continuous methods, such as Denoising Diffusion Probabilistic Models, highlighting that while continuous methods are theoretically grounded, their computational complexity and challenges in modeling often limit their practical application. By leveraging Girsanov’s Theorem to bound our results, we were able to establish rigorous mathematical foundations that enable more efficient simulation generation. This approach not only provides valuable insights into the relationship between discrete and continuous methods but also lays the groundwork for future research by offering a robust framework for bounding and refining model predictions in complex systems.

## References

*   [1] J.Ho, A.Jain, and P.Abbeel, “Denoising diffusion probabilistic models,” _arXiv preprint arXiv:2006.11239_, 2020. [Online]. Available: [https://arxiv.org/abs/2006.11239](https://arxiv.org/abs/2006.11239)
*   [2] S.Chen, S.Chewi, J.Li, Y.Li, A.Salim, and A.R. Zhang, “Sampling is as easy as learning the score: Theory for diffusion models with minimal data assumptions,” _arXiv preprint arXiv:2209.11215_, 2022. [Online]. Available: [https://arxiv.org/abs/2209.11215](https://arxiv.org/abs/2209.11215)
*   [3] Y.Song, J.Sohl-Dickstein, D.P. Kingma, A.Kumar, S.Ermon, and B.Poole, “Score-based generative modeling through stochastic differential equations,” _arXiv preprint arXiv:2011.13456_, 2020. [Online]. Available: [https://arxiv.org/pdf/2011.13456](https://arxiv.org/pdf/2011.13456)
*   [4] P.Dhariwal and A.Nichol, “Diffusion models beat gans on image synthesis,” 2021. 
*   [5] E.Yoon, K.Park, S.Kim, and S.Lim, “Score-based generative models with lévy processes,” _NeurIPS Conference Proceedings_, 2023. [Online]. Available: [https://papers.neurips.cc/paper_files/paper/2023/file/8011b23e1dc3f57e1b6211ccad498919-Paper-Conference.pdf](https://papers.neurips.cc/paper_files/paper/2023/file/8011b23e1dc3f57e1b6211ccad498919-Paper-Conference.pdf)
*   [6] T.M. Cover and J.A. Thomas, _Elements of Information Theory_, 2nd ed.Hoboken, NJ, USA: Wiley-Interscience, 2006. 
*   [7] M.S. Pinsker, “Information and information stability of random variables and processes,” _Soviet Math. Dokl._, vol.4, pp. 537–541, 1964. 
*   [8] D.Bakry, I.Gentil, and M.Ledoux, _Analysis and Geometry of Markov Diffusion Operators_, ser. Grundlehren der mathematischen Wissenschaften.Cham: Springer, 2014, vol. 348. [Online]. Available: [https://link.springer.com/book/10.1007/978-3-319-00227-9](https://link.springer.com/book/10.1007/978-3-319-00227-9)
*   [9] T.Tao, “Talagrand’s concentration inequality,” 2009, accessed: 2024-04-27. [Online]. Available: [https://terrytao.wordpress.com/2009/06/09/talagrands-concentration-inequality/](https://terrytao.wordpress.com/2009/06/09/talagrands-concentration-inequality/)
*   [10] I.V. Girsanov, “On transforming a certain class of stochastic processes by absolutely continuous substitution of measures,” _Theory of Probability & Its Applications_, vol.5, no.3, pp. 285–301, 1960. [Online]. Available: [https://doi.org/10.1137/1105027](https://doi.org/10.1137/1105027)
*   [11] M.S. Albergo, N.M. Boffi, and E.Vanden-Eijnden, “Stochastic interpolants: A unifying framework for flows and diffusions,” 2023. 
*   [12] T.Rowland, “Radon–nikodym derivative,” _MathWorld–A Wolfram Web Resource_, 2023. [Online]. Available: [https://mathworld.wolfram.com/Radon-NikodymDerivative.html](https://mathworld.wolfram.com/Radon-NikodymDerivative.html)
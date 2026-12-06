import matplotlib.pyplot as plt
from scipy.stats import beta as BetaDist
import numpy as np
from enum import Enum

ab_min = 2
ab_max = 12

R_min = 2
R_max = 10

# D = 5 # deposit
# d_pen = 1 # collateral penalty

class Strategy(Enum):
    Aggressive = 0
    Conservative = 1
    Opportunistic = 2
    Reactive = 3
    Honest = 4

def initialize_ab(strategy, reliability=0):
    match strategy:
        case Strategy.Aggressive:
            alpha = ab_min
            beta = ab_max
            return [alpha, beta]
        case Strategy.Conservative:
            alpha = ab_max
            beta = ab_min
            return [alpha, beta]
        case Strategy.Opportunistic:
            alpha = ab_max - (ab_max - ab_min) * reliability
            beta = ab_min + (ab_max - ab_min) * reliability
            return [alpha, beta]
        case Strategy.Reactive:
            alpha = (ab_min + ab_max) / 2
            beta = alpha
            return [alpha, beta]
        case _:
            print("Not a valid strategy")

def opportunistic_ab(reliability):
    alpha = ab_max - (ab_max - ab_min) * reliability
    beta = ab_min + (ab_max - ab_min) * reliability
    return [alpha, beta]

def reactive_ab(alpha, beta, P, k=2):
    alpha = max(ab_min, min(alpha - k*(2*P-1), ab_max))
    beta = max(ab_min, min(beta + k*(2*P-1), ab_max))
    return [alpha, beta]

# def opportunistic_strat(s):
#     alpha = ab_max - (ab_max - ab_min) * ((s - R_min) / (R_max - R_min))
#     beta = ab_min + (ab_max - ab_min) * ((s - R_min) / (R_max - R_min))
#     return beta_sample(alpha, beta)
#
# def reactive_strat(P):
#     mid = (ab_max + ab_min)/2
#     alpha = mid - (ab_max - ab_min) * (delta)
#     beta = mid + (ab_max - ab_min) * (delta)
#     return beta_sample(alpha, beta)
# # TODO


# def progressive_strat(d): # collateral deposit remaining
#     alpha = ab_min + (ab_max - ab_min) * ((D - d) / (D - d_pen))
#     beta = ab_max - (ab_max - ab_min) * ((D - d) / (D - d_pen))
#     return beta_sample(alpha, beta)

# def balanced_strat():
#     ab_tilde = (ab_max + ab_min) / 2
#     return beta_sample(ab_tilde, ab_tilde)

# def conservative_strat():
#     alpha = ab_max
#     beta = ab_min
#     return beta_sample(alpha, beta)
#
# def aggressive_strat():
#     alpha = ab_min
#     beta = ab_max
#     return beta_sample(alpha, beta)



def partial_length():
    alpha = 1
    beta = 10
    return BetaDist.rvs(alpha, beta)

def rep_iot_threshold():
    alpha = 2
    beta = 5
    return BetaDist.rvs(alpha, beta)

def beta_sample(alpha, beta):
    try:
        return BetaDist.rvs(alpha, beta)
    except:
        print("Parameters are negative")

def plot_beta():
    ab_mid = int((ab_min + ab_max)/2)
    ab_array = [(ab_min, ab_max), (ab_mid, ab_mid), (ab_max, ab_min)]
    dashes = ['--', '-', '-.']
    # colours = ['#F54A00', '#5CF000', '#9400F0']
    # Reddish-Orange, Green, Pinkish-Purple
    colours = ['#F54A00', '#009E73', '#AA00AA']

    plt.subplots(figsize=(6.3,3.5))
    for i, ab in enumerate(ab_array):
        alpha = ab[0]
        beta = ab[1]
        plt_label = r'$(\alpha, \beta)=({}, {})$'.format(alpha, beta)
        x = np.linspace(0, 1, 100, True)
        y = [BetaDist.pdf(xi, alpha, beta) for xi in x]
        plt.plot(x,y, label=plt_label, linestyle=dashes[i], color=colours[i])

    plt.legend()
    plt_title = r'Beta Distributions for Behavioural Strategies—$(b_{\min},b_{\max})=$'
    vals = '({}, {})'.format(ab_min, ab_max)
    plt.title(plt_title + vals)
    plt.xlabel(r'Honesty Factor $h$', fontsize=10)
    plt.ylabel(r'Probability Density', fontsize=10)
    plt.tight_layout()
    plt.show()

#plot_beta()
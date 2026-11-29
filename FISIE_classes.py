from scipy.stats import beta as BetaDist
import StrategyDistributions as BD
from StrategyDistributions import Strategy
from random import random
import numpy.random as np_rand
import numpy as np

# static
class IIMSC:
    rep_min = 2  # R_min
    rep_max = 10  # R_max
    rep_init = 7 # R_init
    rep_inc = 1  # r^+
    rep_dec = 2  # r^-
    collateral_dec = 1  # d^-
    deposit = 3  # D

    # default is 50/50
    theta_r = 0.5
    theta_d = 0.5

    @classmethod
    def theta(cls, r):
        if r < 0 or r > 1:
            raise ValueError("theta_r must be between 0 and 1")
        cls.theta_r = r
        cls.theta_d = 1-r

# static
class IoTDevices:
    alpha = 1
    beta = 10
    @staticmethod
    def partial_sample_length():
        return BetaDist.rvs(1, 10)

    @staticmethod
    def rep_threshold(self):
        return 10*BetaDist.rvs(2,5)

    @staticmethod
    def prob_pass_audit(fog_node):
        if random() < 0.2: # No partial verification
            return 1
        Audit.audit_cycle += 1
        ell = IoTDevices.partial_sample_length()
        h = fog_node.honesty
        if ell > h:
            return 0
        elif ell == 0 or h == 1:
            return 1
        else: # 0 < ell <= h < 1
            eta = (h-ell)/(1-ell)
            if eta > h:
                print("Error, eta > h")
            return eta

    @staticmethod
    def cost_payment():
        cost = np_rand.gamma(3, 0.2) # The cost of the request
        payment = cost * (1 + BetaDist.rvs(2, 10))
        return [cost, payment]


class FogNode:
    fog_id = 0
    def __init__(self, strat):
        self.fog_id = FogNode.fog_id
        self.reputation = IIMSC.rep_init
        self.kappa = 2
        self.honesty = 0
        self.threshold = 0
        self.strategy = strat
        self.collateral = IIMSC.deposit
        self.profit = 0 # Accumulated payments
        self.active = True
        self.audit_total = 0
        self.audits_passed = 0
        self.pass_rate = np.nan
        self.reliability = self.calc_reliability()

        if self.strategy == Strategy.Opportunistic:
            self.alpha, self.beta = BD.initialize_ab(strat, self.reliability)
        else:
            self.alpha, self.beta = BD.initialize_ab(strat)

        self.update_honesty() # initial honesty
        FogNode.fog_id+=1

    def calc_reliability(self):
        rep_standardized = (self.reputation - IIMSC.rep_min)/(IIMSC.rep_max - IIMSC.rep_min)
        col_standardized = self.collateral/IIMSC.deposit
        return IIMSC.theta_r*rep_standardized + IIMSC.theta_d*col_standardized

    def update_honesty(self):
        match self.strategy:
            case Strategy.Aggressive:
                self.honesty = BD.aggressive_strat()
            case Strategy.Conservative:
                self.honesty = BD.conservative_strat()
            case Strategy.Opportunistic:
                self.honesty = BD.opportunistic_strat(self.reliability)
            case Strategy.Reactive:
                self.honesty = BD.reactive_strat(self.reliability-self.reliability0)

            case _:
                print("Not a valid strategy")

    def update_rate(self, audit_passed):
        self.audit_total += 1
        self.audits_passed += (audit_passed == 1)
        self.pass_rate = self.audits_passed / self.audit_total



class Audit:
    audit_cycle = 1
    def __init__(self, fnode, oracle=True, audit_pass = True):
        self.fog_node = fnode
        self.type = (oracle == True)
        self.audit_pass = (audit_pass == True)
        self.audit_cycle = Audit.audit_cycle


class Request:
    req_id = 1
    def __init__(self):
        k1=5
        k2=0.2
        self.overhead = np_rand.gamma(10, 0.005) # The overhead
        self.size = k1*np_rand.gamma(2, 0.5) #\alpha = 3, \beta=5
        self.cost = self.overhead + k2* self.size
        # Gives expected cost of 1.05

    def get_request(self):
        return [self.size, self.cost]


class IoTFogEnv:
    PROFILES = {
        "dev": {
            "a": {"learning_rate": 0.01, "layers": 2},
            "b": {"timeout": 5, "retries": 1},
        },
        "prod": {
            "a": {"learning_rate": 0.001, "layers": 12},
            "b": {"timeout": 30, "retries": 5},
        },
    }

    def __init__(self, profile_name):
        cfg = self.PROFILES[profile_name]
        # ** unpacks the dictionary directly into keyword arguments
        self.a = A(**cfg["a"])
        self.b = B(**cfg["b"])


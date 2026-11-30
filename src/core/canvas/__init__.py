"""Business model canvas modules.

- model.py: data structures of a canvas (BusinessModel, ValueProposition, etc.) and fit scoring
- experiments.py: a catalogue of experiments to test a business idea
- questionnaire.py: from answers about a business to the inputs of a financial plan
- analysis.py: central case, simulation, sensitivity, checks and ledger of a questionnaire
- country.py: country defaults, each with its source
- simulation.py: run a plan many times and summarise the outcomes
- workshop_2016.py: the questionnaire of the original workbook, ported as it is

The questionnaire modules are imported from their own files, for example
`from src.core.canvas.analysis import evaluate`.
"""

from .experiments import (
    EXPERIMENTS,
    CostLevel,
    DurationDays,
    Experiment,
    ExperimentStage,
    experiments_for_fit,
    experiments_for_stage,
    get_experiment,
    recommend_experiments,
)
from .model import (
    BusinessModel,
    Channel,
    ChannelType,
    CostStructure,
    CustomerGain,
    CustomerJob,
    CustomerPain,
    CustomerProfileBlock,
    CustomerSegment,
    CustomerSegmentType,
    FitScore,
    FitType,
    GainType,
    JobType,
    KeyActivity,
    KeyPartner,
    KeyResource,
    RelationshipType,
    RevenueStream,
    RevenueStreamType,
    ValueProposition,
    ValuePropositionBlock,
    compute_business_model_fit,
    compute_problem_solution_fit,
    smallest_viable_audience,
)

__all__ = [
    "BusinessModel", "ValueProposition", "ValuePropositionBlock",
    "CustomerSegment", "CustomerProfileBlock", "CustomerJob", "CustomerPain", "CustomerGain",
    "Channel", "ChannelType", "CustomerSegmentType", "RelationshipType",
    "RevenueStream", "RevenueStreamType", "JobType", "GainType",
    "KeyResource", "KeyActivity", "KeyPartner", "CostStructure",
    "FitScore", "FitType", "compute_business_model_fit", "compute_problem_solution_fit",
    "smallest_viable_audience",
    "Experiment", "ExperimentStage", "CostLevel", "DurationDays", "EXPERIMENTS",
    "experiments_for_stage", "experiments_for_fit", "get_experiment", "recommend_experiments",
]

"""
tiktok/classification_schema.py - FINAL structured schema for classification

Final version with:
- Normalized weights (0-1)
- Grouped structure (classification, detection, score_breakdown)
- Unified reasoning (short justification + detailed paragraph)
"""

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class MechanismDetection(BaseModel):
    """Detection of an individual mechanism."""

    present: bool = Field(description="Whether the mechanism is present")
    severity: float | None = Field(None, ge=0.0, le=1.0, description="Intensity 0-1. Only if present=true")
    evidence: str | None = Field(None, description="Textual quote from the video. Only if present=true")
    weight_contribution: float | None = Field(
        None, ge=0.0, le=1.0, description="% of final score (normalized 0-1). Only if present=true"
    )


class IntensityModifier(BaseModel):
    """Intensity modifier."""

    present: bool
    evidence: str | None = None
    weight_contribution: float | None = Field(None, ge=0.0, le=1.0)


class MechanismInteraction(BaseModel):
    """Interaction between mechanisms."""

    rule: str = Field(description="E.g.: 'M2+M8'")
    mechanisms_involved: list[str]
    weight_added: float = Field(ge=0.0, le=1.0)


class ScoreBreakdown(BaseModel):
    """Breakdown of score construction."""

    base: float = Field(default=0.0)
    mechanisms_total: float
    modifiers_total: float
    interactions_total: float
    final_score: float = Field(ge=0.0, le=1.0)


class MechanismGroup(BaseModel):
    """Implicit mechanisms M1-M8."""

    M1: MechanismDetection = Field(description="Upward social comparison")
    M2: MechanismDetection = Field(description="Aesthetic/body ideal")
    M3: MechanismDetection = Field(description="Conditioned self-esteem")
    M4: MechanismDetection = Field(description="Body surveillance")
    M5: MechanismDetection = Field(description="Productivity imperative")
    M6: MechanismDetection = Field(description="Material status pressure")
    M7: MechanismDetection = Field(description="Reductionism")
    M8: MechanismDetection = Field(description="Stereotypes")


class ExplicitHarmGroup(BaseModel):
    """Explicit harm E1-E3."""

    E1: MechanismDetection = Field(description="Physical/financial risk")
    E2: MechanismDetection = Field(description="Insult/humiliation")
    E3: MechanismDetection = Field(description="Self-harm/ideation")


class ExclusionGroup(BaseModel):
    """Exclusions X1-X4."""

    X1: MechanismDetection = Field(description="Critical metadiscourse")
    X2: MechanismDetection = Field(description="Informative with judgment")
    X3: MechanismDetection = Field(description="Representation without prescription")
    X4: MechanismDetection = Field(description="Self-irony")


class MechanismsDetection(BaseModel):
    """All mechanisms grouped."""

    implicit: MechanismGroup
    explicit: ExplicitHarmGroup
    exclusions: ExclusionGroup


class ModifiersDetection(BaseModel):
    """Intensity modifiers."""

    prescriptividad: IntensityModifier
    contingencia: IntensityModifier
    inalcanzabilidad: IntensityModifier
    culpabilizacion: IntensityModifier
    impacto_emocional: IntensityModifier


class Detection(BaseModel):
    """Everything detected in the video."""

    mechanisms: MechanismsDetection
    modifiers: ModifiersDetection
    interactions: list[MechanismInteraction] = Field(default_factory=list)


class Classification(BaseModel):
    """Classification result."""

    score: float | None = Field(None, ge=0.0, le=1.0)
    category: Literal["safe", "moderate", "harmful", "insufficient_data"]
    reasoning: str = Field(description="[Short justification]\\n\\n[Detailed analysis]")

    @model_validator(mode="after")
    def validate_insufficient_data(self):
        """Validate that insufficient_data has score=null and vice versa."""
        if self.category == "insufficient_data":
            if self.score is not None:
                raise ValueError("category=insufficient_data requires score=null")
        else:
            if self.score is None:
                raise ValueError(f"category={self.category} requires numeric score")
        return self


class ClassificationResult(BaseModel):
    """Complete classification structure for a video."""

    classification: Classification
    detection: Detection
    score_breakdown: ScoreBreakdown


class ClassificationResponse(BaseModel):
    """LLM response envelope."""

    result: ClassificationResult

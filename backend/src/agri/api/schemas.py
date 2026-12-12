from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

Season = Literal["Aus", "Aman", "Boro"]


class RegisterIn(BaseModel):
    phone: str = Field(pattern=r"^\+?[0-9]{7,15}$")
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    language: Literal["bn", "en"] = "bn"


class LoginIn(BaseModel):
    phone: str
    password: str


class LandIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    latitude: float = Field(ge=20, le=27)
    longitude: float = Field(ge=87.5, le=93)
    area_decimal: float = Field(gt=0)
    land_type: Literal["HL", "MHL", "MLL", "LL", "VLL"] | None = None
    soil_type_id: str | None = None
    percolation_mm_day: float | None = Field(default=None, ge=0)
    bund_height_mm: float | None = Field(default=None, gt=0)
    elevation_m: float | None = None


class LandPatch(BaseModel):
    name: str | None = None
    latitude: float | None = Field(default=None, ge=20, le=27)
    longitude: float | None = Field(default=None, ge=87.5, le=93)
    area_decimal: float | None = Field(default=None, gt=0)
    land_type: Literal["HL", "MHL", "MLL", "LL", "VLL"] | None = None
    soil_type_id: str | None = None
    percolation_mm_day: float | None = Field(default=None, ge=0)
    bund_height_mm: float | None = Field(default=None, gt=0)
    elevation_m: float | None = None


class CycleIn(BaseModel):
    variety_id: str | None = None
    season: Season
    establishment: Literal["transplanted", "direct_seeded"] = "transplanted"
    sowing_date: date | None = None
    transplanting_date: date | None = None
    expected_harvest_date: date | None = None
    yield_goal_t_ha: float | None = Field(default=None, gt=0)
    status: Literal["planned", "active"] = "active"
    notes: str | None = None


class CycleHarvest(BaseModel):
    harvested_on: date
    status: Literal["harvested", "abandoned"] = "harvested"


class IrrigationLogIn(BaseModel):
    irrigated_on: date
    amount_mm: float = Field(ge=0)
    method: Literal["AWD", "continuous_flooding", "other"] = "AWD"
    tube_level_before_mm: float | None = None
    source: Literal["farmer", "advice_followed"] = "farmer"
    notes: str | None = None
    crop_cycle_id: UUID | None = None


class FertilizerLogIn(BaseModel):
    applied_on: date
    material_kind: Literal["chemical", "organic"] = "chemical"
    material_name: str = Field(min_length=1)
    amount_kg: float = Field(gt=0)
    purpose: str | None = None
    notes: str | None = None
    crop_cycle_id: UUID | None = None
    # organic manure or an unlisted product: the farmer/advisor supplies the nutrient kg
    n_kg: float | None = Field(default=None, ge=0)
    p_kg: float | None = Field(default=None, ge=0)
    k_kg: float | None = Field(default=None, ge=0)
    s_kg: float | None = Field(default=None, ge=0)
    zn_kg: float | None = Field(default=None, ge=0)


class WaterObservationIn(BaseModel):
    observed_on: date
    z_obs_mm: float = Field(description="tube reading, mm relative to soil surface (negative = below ground)")


class IrrigationAdviceIn(BaseModel):
    on: date | None = None
    flowering: bool = False
    percolation_scenario: Literal["low", "typical", "high"] = Field(
        default="typical", description="which sourced soil percolation value to use when the land has no percolation_mm_day")


class VarietyAdviceIn(BaseModel):
    season: Season
    on: date | None = Field(default=None, description="planned transplanting date; default today")
    needs: list[Literal["salinity", "drought", "flood", "cold", "tidal", "haor", "char"]] = []
    max_duration_days: int | None = Field(default=None, ge=60, le=220)
    limit: int = Field(default=5, ge=1, le=20)


class SoilTest(BaseModel):
    N: float | None = Field(default=None, description="total N, %")
    P: float | None = Field(default=None, description="Olsen P, ug/g")
    K: float | None = Field(default=None, description="exchangeable K, meq/100g")
    S: float | None = Field(default=None, description="S, ug/g")
    Zn: float | None = Field(default=None, description="DTPA Zn, ug/g")


class FertilizerAdviceIn(BaseModel):
    season: Season
    yield_goal_t_ha: float | None = None
    soil_test: SoilTest | None = None
    aman_type: Literal["T.Aman", "B.Aman"] = "T.Aman"


class SpeechIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class DiseaseIn(BaseModel):
    spots: list[Literal["g", "y", "r"]] = Field(min_length=5, max_length=5)  # fine, some plants, many plants
    sign: Literal["spot", "burn", "yellow", "bug"] | None = None
    image: str | None = Field(default=None, max_length=6_000_000)  # base64 JPEG/PNG/WEBP; needed when a spot is not fine
    parent_id: UUID | None = None  # the report this walk follows up


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: UUID | None = None
    land_id: UUID | None = None


class FarmRowIn(BaseModel):
    kind: Literal["expense", "income", "harvest"]
    category: Literal["seed", "fertilizer", "pesticide", "irrigation", "labor", "land_prep", "transport", "other"] | None = None
    item: str = Field(default="", max_length=200)
    entry_date: date | None = None
    qty_kg: float | None = Field(default=None, ge=0, le=1e7)
    amount_bdt: float | None = Field(default=None, ge=0, le=1e9)

    @model_validator(mode="after")
    def complete(self):
        if self.kind == "expense" and not self.category:
            raise ValueError("an expense needs a category")
        if self.kind == "harvest" and self.qty_kg is None:
            raise ValueError("a harvest needs kilograms")
        if self.kind != "harvest" and self.amount_bdt is None:
            raise ValueError("money rows need an amount")
        return self


class FarmEntriesIn(BaseModel):
    season: Season
    year: int = Field(ge=2000, le=2100)
    source: Literal["manual", "memo"]
    entries: list[FarmRowIn] = Field(min_length=1, max_length=100)


class MemoIn(BaseModel):
    year: int = Field(ge=2000, le=2100)
    text: str = Field(default="", max_length=4000)
    file: str | None = Field(default=None, max_length=11_000_000)  # base64 photo, PDF or voice note
    mime: str | None = Field(default=None, pattern=r"^(image/(jpeg|png|webp)|application/pdf|audio/[\w.+-]+)(;.*)?$")

    @model_validator(mode="after")
    def something(self):
        if not (self.text.strip() or (self.file and self.mime)):
            raise ValueError("send a note or a file")
        return self

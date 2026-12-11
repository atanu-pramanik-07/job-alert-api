from typing import Literal, Optional
from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator

ExperienceLevel = Literal["any", "intern", "fresher", "1-3", "3-6", "6+"]
JobTypeOption = Literal["any", "fulltime", "internship", "contract", "parttime"]


class QuickReferralLink(BaseModel):
    label: str
    category: Literal["alumni", "employee", "recruiter", "tech_leader", "referral_post"]
    url: str


class JobSearchRequest(BaseModel):
    role: Optional[str] = Field(default=None, description="Single role (backward-compatible)")
    roles: list[str] = Field(default_factory=list, description="Multiple desired job roles (1 to 6)")
    company: str = Field(default="any company")
    location: str = Field(default="India")
    country: str = Field(default="India")
    college: Optional[str] = Field(default=None, description="Optional college/university name for alumni referral links")
    experience_level: ExperienceLevel = Field(default="any")
    job_type: JobTypeOption = Field(default="any")
    sources: list[str] = Field(default_factory=lambda: ["all"])
    remote_only: bool = Field(default=False)
    hours_old: int = Field(default=168, ge=1, le=720)
    max_results: int = Field(default=20, ge=1, le=50)
    deep_llm_filter: bool = Field(default=False)

    @model_validator(mode="after")
    def normalize_roles(self) -> "JobSearchRequest":
        raw: list[str] = []
        if self.roles:
            raw.extend(self.roles)
        if self.role and self.role.strip():
            raw.extend(part.strip() for part in self.role.split(",") if part.strip())

        cleaned: list[str] = []
        seen: set[str] = set()
        for item in raw:
            r = str(item or "").strip()
            if len(r) < 2:
                continue
            key = r.lower()
            if key not in seen:
                seen.add(key)
                cleaned.append(r)

        if not cleaned:
            raise ValueError("Provide at least one desired role (2+ characters).")
        self.roles = cleaned[:6]
        self.role = ", ".join(self.roles)
        return self

    @field_validator("company", mode="before")
    @classmethod
    def normalize_company(cls, value: Optional[str]) -> str:
        cleaned = str(value or "").strip()
        if cleaned.lower() in {"", "any", "all", "all companies", "any company", "*"}:
            return "any company"
        return cleaned

    @field_validator("college", mode="before")
    @classmethod
    def normalize_college(cls, value: Optional[str]) -> Optional[str]:
        cleaned = str(value or "").strip()
        return cleaned or None

    @field_validator("sources", mode="before")
    @classmethod
    def normalize_sources(cls, value: Optional[list[str]]) -> list[str]:
        if not value:
            return ["all"]
        cleaned = [str(v).strip().lower() for v in value if str(v).strip()]
        return ["all"] if not cleaned or "all" in cleaned else cleaned


class JobListing(BaseModel):
    title: str
    company: str
    location: str
    url: str
    source: str
    source_platform: str
    matched_role: Optional[str] = None
    posted_at: Optional[str] = None
    is_remote: Optional[bool] = None
    min_years_detected: Optional[int] = None
    description_snippet: str = ""
    link_status: Literal["VERIFIED_LIVE", "TRUSTED_BOARD_PROTECTED"]
    trust_score: int = Field(ge=0, le=100)
    referral_links: list[QuickReferralLink] = Field(default_factory=list)


class JobSearchResponse(BaseModel):
    query_role: str
    query_roles: list[str]
    query_company: str
    query_college: Optional[str] = None
    experience_level: ExperienceLevel
    job_type: JobTypeOption
    search_mode: Literal["ANY_COMPANY", "SPECIFIC_COMPANY"]
    total_found_raw: int
    rejected_fake_or_dead: int
    returned_count: int
    sources_used: list[str]
    jobs: list[JobListing]


class JobVerifyRequest(BaseModel):
    job_url: Optional[HttpUrl] = None
    claimed_company: Optional[str] = None
    job_text: Optional[str] = None


class FakeJobVerdict(BaseModel):
    verdict: Literal["REAL", "LIKELY_REAL", "SUSPICIOUS", "FAKE", "EXPIRED"]
    confidence_score: int = Field(ge=0, le=100)
    detected_company: str
    detected_role: str
    domain_analysis: str
    red_flags: list[str] = Field(default_factory=list)
    green_flags: list[str] = Field(default_factory=list)
    reasoning: str
    recommended_action: str


class JobVerifyResponse(BaseModel):
    job_url: Optional[str] = None
    final_url: Optional[str] = None
    input_mode: Literal["URL", "TEXT_OR_FILE", "URL_WITH_FALLBACK"]
    scrape_blocked: bool = False
    http_status: Optional[int] = None
    deterministic_flags: list[str]
    result: FakeJobVerdict


class ExtractedJDRequirements(BaseModel):
    job_title: str
    company_name: str
    must_have_skills: list[str] = Field(default_factory=list)
    nice_to_have_skills: list[str] = Field(default_factory=list)
    min_experience_years: Optional[float] = None
    experience_summary: str
    education_requirements: list[str] = Field(default_factory=list)
    location_and_work_auth: str = ""
    key_responsibilities: list[str] = Field(default_factory=list)


class EligibilityVerdict(BaseModel):
    eligibility_status: Literal["ELIGIBLE", "PARTIALLY_ELIGIBLE", "NOT_ELIGIBLE"]
    match_score: int = Field(ge=0, le=100)
    matched_skills: list[str] = Field(default_factory=list)
    missing_must_have_skills: list[str] = Field(default_factory=list)
    missing_nice_to_have_skills: list[str] = Field(default_factory=list)
    experience_assessment: str
    education_assessment: str
    strengths: list[str] = Field(default_factory=list)
    gaps_and_blockers: list[str] = Field(default_factory=list)
    resume_improvement_tips: list[str] = Field(default_factory=list)
    verdict_summary: str


class EligibilityTextRequest(BaseModel):
    job_url: Optional[HttpUrl] = None
    job_text: Optional[str] = None
    resume_text: str = Field(..., min_length=50)


class EligibilityResponse(BaseModel):
    job_url: Optional[str] = None
    input_mode: Literal["URL", "TEXT_OR_FILE", "URL_WITH_FALLBACK"]
    job_authenticity_warning: Optional[str] = None
    extracted_requirements: ExtractedJDRequirements
    evaluation: EligibilityVerdict


class ReferralFindRequest(BaseModel):
    company: str = Field(..., min_length=2)
    role: Optional[str] = Field(default="")
    location: str = Field(default="India")
    college: Optional[str] = Field(default=None)
    job_url: Optional[HttpUrl] = Field(default=None)
    max_per_category: int = Field(default=6, ge=2, le=12)
    generate_templates: bool = Field(default=True)

    @field_validator("college", mode="before")
    @classmethod
    def clean_college(cls, value: Optional[str]) -> Optional[str]:
        cleaned = str(value or "").strip()
        return cleaned or None


class PersonProfile(BaseModel):
    name: str
    headline: str
    profile_url: str
    category: Literal["alumni", "employee", "recruiter", "tech_leader"]
    snippet: str = ""


class ReferralPost(BaseModel):
    title: str
    post_url: str
    snippet: str = ""


class OutreachTemplates(BaseModel):
    alumni_referral_dm: str = Field(description="Short LinkedIn DM for college alumni or peer employee referral")
    recruiter_cold_email_subject: str
    recruiter_cold_email_body: str
    tech_leader_cold_email_subject: str
    tech_leader_cold_email_body: str


class ReferralFindResponse(BaseModel):
    company: str
    role: str
    college: Optional[str] = None
    quick_links: list[QuickReferralLink]
    alumni: list[PersonProfile]
    employees: list[PersonProfile]
    recruiters: list[PersonProfile]
    tech_leaders: list[PersonProfile]
    referral_posts: list[ReferralPost]
    outreach_templates: Optional[OutreachTemplates] = None
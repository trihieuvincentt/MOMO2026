from pydantic import BaseModel, Field, field_validator


class ConversationMessage(BaseModel):
    index: int = Field(ge=0)
    sender: str = Field(min_length=1, max_length=100)
    text: str = Field(max_length=20_000)
    urls: list[str] = Field(default_factory=list, max_length=20)


class ConversationIndicator(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=2_000)
    confidence: float = Field(ge=0.0, le=1.0)
    message_indexes: list[int] = Field(default_factory=list, max_length=100)


class ConversationExtraction(BaseModel):
    messages: list[ConversationMessage] = Field(default_factory=list, max_length=200)
    indicators: list[ConversationIndicator] = Field(default_factory=list, max_length=100)
    limitations: list[str] = Field(default_factory=list, max_length=100)
    status: str = "success"

    @field_validator("limitations")
    @classmethod
    def bounded_limitations(cls, values: list[str]) -> list[str]:
        return [str(value)[:2_000] for value in values]

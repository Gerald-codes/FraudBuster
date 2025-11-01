from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Optional as _Optional

DESCRIPTOR: _descriptor.FileDescriptor

class ReviewRequest(_message.Message):
    __slots__ = ("review_text",)
    REVIEW_TEXT_FIELD_NUMBER: _ClassVar[int]
    review_text: str
    def __init__(self, review_text: _Optional[str] = ...) -> None: ...

class ReviewResponse(_message.Message):
    __slots__ = ("classification", "confidence")
    CLASSIFICATION_FIELD_NUMBER: _ClassVar[int]
    CONFIDENCE_FIELD_NUMBER: _ClassVar[int]
    classification: str
    confidence: float
    def __init__(self, classification: _Optional[str] = ..., confidence: _Optional[float] = ...) -> None: ...

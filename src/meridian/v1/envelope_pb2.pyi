from meridian.v1 import journal_pb2 as _journal_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Iterable as _Iterable, Mapping as _Mapping, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class SubjectKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SUBJECT_KIND_UNSPECIFIED: _ClassVar[SubjectKind]
    SUBJECT_KIND_SERVICE_ACCOUNT: _ClassVar[SubjectKind]
    SUBJECT_KIND_PERSON: _ClassVar[SubjectKind]
SUBJECT_KIND_UNSPECIFIED: SubjectKind
SUBJECT_KIND_SERVICE_ACCOUNT: SubjectKind
SUBJECT_KIND_PERSON: SubjectKind

class MessageMeta(_message.Message):
    __slots__ = ("message_id", "correlation_id", "causation_id", "publisher_instance_id", "topic", "schema_version", "published_at_ns", "acting_for_subject", "acting_for_kind", "owner_subject", "algorithm_id", "acting_through_delegation", "acting_through_client", "prepared_call_id", "account_scope", "account_scope_applies", "connectivity_allowed", "connectivity_demo", "on_behalf_of_instance_id", "read_after", "shard", "shard_epoch", "deadline_ns", "shard_generation", "routed_tokens", "publisher_sequence", "previous_sequence", "acting_for_assertion", "scope_statement")
    MESSAGE_ID_FIELD_NUMBER: _ClassVar[int]
    CORRELATION_ID_FIELD_NUMBER: _ClassVar[int]
    CAUSATION_ID_FIELD_NUMBER: _ClassVar[int]
    PUBLISHER_INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    TOPIC_FIELD_NUMBER: _ClassVar[int]
    SCHEMA_VERSION_FIELD_NUMBER: _ClassVar[int]
    PUBLISHED_AT_NS_FIELD_NUMBER: _ClassVar[int]
    ACTING_FOR_SUBJECT_FIELD_NUMBER: _ClassVar[int]
    ACTING_FOR_KIND_FIELD_NUMBER: _ClassVar[int]
    OWNER_SUBJECT_FIELD_NUMBER: _ClassVar[int]
    ALGORITHM_ID_FIELD_NUMBER: _ClassVar[int]
    ACTING_THROUGH_DELEGATION_FIELD_NUMBER: _ClassVar[int]
    ACTING_THROUGH_CLIENT_FIELD_NUMBER: _ClassVar[int]
    PREPARED_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_SCOPE_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_SCOPE_APPLIES_FIELD_NUMBER: _ClassVar[int]
    CONNECTIVITY_ALLOWED_FIELD_NUMBER: _ClassVar[int]
    CONNECTIVITY_DEMO_FIELD_NUMBER: _ClassVar[int]
    ON_BEHALF_OF_INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    READ_AFTER_FIELD_NUMBER: _ClassVar[int]
    SHARD_FIELD_NUMBER: _ClassVar[int]
    SHARD_EPOCH_FIELD_NUMBER: _ClassVar[int]
    DEADLINE_NS_FIELD_NUMBER: _ClassVar[int]
    SHARD_GENERATION_FIELD_NUMBER: _ClassVar[int]
    ROUTED_TOKENS_FIELD_NUMBER: _ClassVar[int]
    PUBLISHER_SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    PREVIOUS_SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    ACTING_FOR_ASSERTION_FIELD_NUMBER: _ClassVar[int]
    SCOPE_STATEMENT_FIELD_NUMBER: _ClassVar[int]
    message_id: str
    correlation_id: str
    causation_id: str
    publisher_instance_id: str
    topic: str
    schema_version: str
    published_at_ns: int
    acting_for_subject: str
    acting_for_kind: SubjectKind
    owner_subject: str
    algorithm_id: str
    acting_through_delegation: str
    acting_through_client: str
    prepared_call_id: str
    account_scope: _containers.RepeatedScalarFieldContainer[str]
    account_scope_applies: bool
    connectivity_allowed: bool
    connectivity_demo: bool
    on_behalf_of_instance_id: str
    read_after: _journal_pb2.Watermark
    shard: int
    shard_epoch: int
    deadline_ns: int
    shard_generation: int
    routed_tokens: _containers.RepeatedCompositeFieldContainer[RoutedToken]
    publisher_sequence: int
    previous_sequence: int
    acting_for_assertion: bytes
    scope_statement: bytes
    def __init__(self, message_id: _Optional[str] = ..., correlation_id: _Optional[str] = ..., causation_id: _Optional[str] = ..., publisher_instance_id: _Optional[str] = ..., topic: _Optional[str] = ..., schema_version: _Optional[str] = ..., published_at_ns: _Optional[int] = ..., acting_for_subject: _Optional[str] = ..., acting_for_kind: _Optional[_Union[SubjectKind, str]] = ..., owner_subject: _Optional[str] = ..., algorithm_id: _Optional[str] = ..., acting_through_delegation: _Optional[str] = ..., acting_through_client: _Optional[str] = ..., prepared_call_id: _Optional[str] = ..., account_scope: _Optional[_Iterable[str]] = ..., account_scope_applies: bool = ..., connectivity_allowed: bool = ..., connectivity_demo: bool = ..., on_behalf_of_instance_id: _Optional[str] = ..., read_after: _Optional[_Union[_journal_pb2.Watermark, _Mapping]] = ..., shard: _Optional[int] = ..., shard_epoch: _Optional[int] = ..., deadline_ns: _Optional[int] = ..., shard_generation: _Optional[int] = ..., routed_tokens: _Optional[_Iterable[_Union[RoutedToken, _Mapping]]] = ..., publisher_sequence: _Optional[int] = ..., previous_sequence: _Optional[int] = ..., acting_for_assertion: _Optional[bytes] = ..., scope_statement: _Optional[bytes] = ...) -> None: ...

class RoutedToken(_message.Message):
    __slots__ = ("generation", "epoch", "item")
    GENERATION_FIELD_NUMBER: _ClassVar[int]
    EPOCH_FIELD_NUMBER: _ClassVar[int]
    ITEM_FIELD_NUMBER: _ClassVar[int]
    generation: int
    epoch: int
    item: str
    def __init__(self, generation: _Optional[int] = ..., epoch: _Optional[int] = ..., item: _Optional[str] = ...) -> None: ...

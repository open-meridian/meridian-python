from meridian.v1 import envelope_pb2 as _envelope_pb2
from meridian.v1 import journal_pb2 as _journal_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Iterable as _Iterable, Mapping as _Mapping, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class GapRecovery(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    GAP_RECOVERY_UNSPECIFIED: _ClassVar[GapRecovery]
    GAP_RECOVERY_BACKFILL: _ClassVar[GapRecovery]
    GAP_RECOVERY_STREAM_ONLY: _ClassVar[GapRecovery]
    GAP_RECOVERY_NONE: _ClassVar[GapRecovery]

class PriceSourceClass(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PRICE_SOURCE_CLASS_UNSPECIFIED: _ClassVar[PriceSourceClass]
    PRICE_SOURCE_CLASS_TRADED: _ClassVar[PriceSourceClass]
    PRICE_SOURCE_CLASS_FIRM_QUOTE: _ClassVar[PriceSourceClass]
    PRICE_SOURCE_CLASS_COMPOSITE: _ClassVar[PriceSourceClass]
    PRICE_SOURCE_CLASS_EVALUATED: _ClassVar[PriceSourceClass]

class ObservationMode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OBSERVATION_MODE_UNSPECIFIED: _ClassVar[ObservationMode]
    OBSERVATION_MODE_PULL: _ClassVar[ObservationMode]
    OBSERVATION_MODE_PUSH: _ClassVar[ObservationMode]
    OBSERVATION_MODE_STREAM: _ClassVar[ObservationMode]

class AccessBasis(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ACCESS_BASIS_UNSPECIFIED: _ClassVar[AccessBasis]
    ACCESS_BASIS_LICENSED: _ClassVar[AccessBasis]
    ACCESS_BASIS_OPEN: _ClassVar[AccessBasis]
    ACCESS_BASIS_PUBLIC_DOMAIN: _ClassVar[AccessBasis]

class Timeliness(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TIMELINESS_UNSPECIFIED: _ClassVar[Timeliness]
    TIMELINESS_REAL_TIME: _ClassVar[Timeliness]
    TIMELINESS_DELAYED: _ClassVar[Timeliness]
    TIMELINESS_END_OF_DAY: _ClassVar[Timeliness]
    TIMELINESS_HISTORICAL: _ClassVar[Timeliness]

class LicenceMeter(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    LICENCE_METER_UNSPECIFIED: _ClassVar[LicenceMeter]
    LICENCE_METER_DISPLAY: _ClassVar[LicenceMeter]
    LICENCE_METER_NON_DISPLAY: _ClassVar[LicenceMeter]
    LICENCE_METER_ENTERPRISE: _ClassVar[LicenceMeter]

class DisplayUnit(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DISPLAY_UNIT_UNSPECIFIED: _ClassVar[DisplayUnit]
    DISPLAY_UNIT_PERSON: _ClassVar[DisplayUnit]
    DISPLAY_UNIT_DEVICE: _ClassVar[DisplayUnit]

class CountBasis(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    COUNT_BASIS_UNSPECIFIED: _ClassVar[CountBasis]
    COUNT_BASIS_SERVED: _ClassVar[CountBasis]
    COUNT_BASIS_ENTITLED: _ClassVar[CountBasis]

class ProfessionalDefinition(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PROFESSIONAL_DEFINITION_UNSPECIFIED: _ClassVar[ProfessionalDefinition]
    PROFESSIONAL_DEFINITION_STANDARD: _ClassVar[ProfessionalDefinition]
    PROFESSIONAL_DEFINITION_VENDOR: _ClassVar[ProfessionalDefinition]

class NonDisplayCategory(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    NON_DISPLAY_CATEGORY_UNSPECIFIED: _ClassVar[NonDisplayCategory]
    NON_DISPLAY_CATEGORY_TRADING_PLATFORM: _ClassVar[NonDisplayCategory]
    NON_DISPLAY_CATEGORY_AUTOMATED_TRADING: _ClassVar[NonDisplayCategory]
    NON_DISPLAY_CATEGORY_INTERNAL: _ClassVar[NonDisplayCategory]
    NON_DISPLAY_CATEGORY_FOR_CLIENTS: _ClassVar[NonDisplayCategory]

class NonDisplayCount(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    NON_DISPLAY_COUNT_UNSPECIFIED: _ClassVar[NonDisplayCount]
    NON_DISPLAY_COUNT_PER_PLUGIN: _ClassVar[NonDisplayCount]
    NON_DISPLAY_COUNT_PER_CATEGORY: _ClassVar[NonDisplayCount]

class EnterpriseReplaces(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ENTERPRISE_REPLACES_UNSPECIFIED: _ClassVar[EnterpriseReplaces]
    ENTERPRISE_REPLACES_DISPLAY_PROFESSIONAL: _ClassVar[EnterpriseReplaces]
    ENTERPRISE_REPLACES_DISPLAY_NON_PROFESSIONAL: _ClassVar[EnterpriseReplaces]
    ENTERPRISE_REPLACES_NON_DISPLAY: _ClassVar[EnterpriseReplaces]

class EnterpriseForm(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ENTERPRISE_FORM_UNSPECIFIED: _ClassVar[EnterpriseForm]
    ENTERPRISE_FORM_FLAT: _ClassVar[EnterpriseForm]
    ENTERPRISE_FORM_CAP: _ClassVar[EnterpriseForm]

class EnterpriseScope(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ENTERPRISE_SCOPE_UNSPECIFIED: _ClassVar[EnterpriseScope]
    ENTERPRISE_SCOPE_DEPLOYMENT: _ClassVar[EnterpriseScope]

class DerivedUse(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DERIVED_USE_UNSPECIFIED: _ClassVar[DerivedUse]
    DERIVED_USE_NOT_RESTRICTED: _ClassVar[DerivedUse]
    DERIVED_USE_INTERNAL_ONLY: _ClassVar[DerivedUse]
    DERIVED_USE_REDISTRIBUTION_NEEDS_LICENCE: _ClassVar[DerivedUse]

class Redistribution(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    REDISTRIBUTION_UNSPECIFIED: _ClassVar[Redistribution]
    REDISTRIBUTION_NOT_ALLOWED: _ClassVar[Redistribution]
    REDISTRIBUTION_LICENCE_REQUIRED: _ClassVar[Redistribution]
    REDISTRIBUTION_ALLOWED_WITH_ATTRIBUTION: _ClassVar[Redistribution]

class OutsideComputation(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OUTSIDE_COMPUTATION_UNSPECIFIED: _ClassVar[OutsideComputation]
    OUTSIDE_COMPUTATION_ALLOWED: _ClassVar[OutsideComputation]
    OUTSIDE_COMPUTATION_PER_REQUEST_NO_RETENTION: _ClassVar[OutsideComputation]
    OUTSIDE_COMPUTATION_NOT_ALLOWED: _ClassVar[OutsideComputation]

class ProhibitedUse(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PROHIBITED_USE_UNSPECIFIED: _ClassVar[ProhibitedUse]
    PROHIBITED_USE_MODEL_TRAINING: _ClassVar[ProhibitedUse]
    PROHIBITED_USE_REPLICATE_SERVICE: _ClassVar[ProhibitedUse]
    PROHIBITED_USE_INDEX_CREATION: _ClassVar[ProhibitedUse]

class CopyrightClass(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    COPYRIGHT_CLASS_UNSPECIFIED: _ClassVar[CopyrightClass]
    COPYRIGHT_CLASS_PUBLIC_DOMAIN: _ClassVar[CopyrightClass]
    COPYRIGHT_CLASS_COPYRIGHT_CITATION_REQUIRED: _ClassVar[CopyrightClass]
    COPYRIGHT_CLASS_COPYRIGHT_PREAPPROVAL_REQUIRED: _ClassVar[CopyrightClass]

class ReportCadence(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    REPORT_CADENCE_UNSPECIFIED: _ClassVar[ReportCadence]
    REPORT_CADENCE_NONE: _ClassVar[ReportCadence]
    REPORT_CADENCE_MONTHLY: _ClassVar[ReportCadence]
    REPORT_CADENCE_ANNUAL_DECLARATION: _ClassVar[ReportCadence]
    REPORT_CADENCE_ON_CHANGE: _ClassVar[ReportCadence]

class NotCarriedReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    NOT_CARRIED_REASON_UNSPECIFIED: _ClassVar[NotCarriedReason]
    NOT_CARRIED_REASON_NO_CONTRACT_MEANING: _ClassVar[NotCarriedReason]
    NOT_CARRIED_REASON_NOT_CONVERTED: _ClassVar[NotCarriedReason]

class AccessLevel(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ACCESS_LEVEL_UNSPECIFIED: _ClassVar[AccessLevel]
    ACCESS_LEVEL_READ: _ClassVar[AccessLevel]
    ACCESS_LEVEL_WRITE: _ClassVar[AccessLevel]
    ACCESS_LEVEL_ADMIN: _ClassVar[AccessLevel]

class SettingColumnType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SETTING_COLUMN_TYPE_UNSPECIFIED: _ClassVar[SettingColumnType]
    SETTING_COLUMN_TYPE_TEXT: _ClassVar[SettingColumnType]
    SETTING_COLUMN_TYPE_INTEGER: _ClassVar[SettingColumnType]
    SETTING_COLUMN_TYPE_DECIMAL: _ClassVar[SettingColumnType]
    SETTING_COLUMN_TYPE_DATE: _ClassVar[SettingColumnType]
    SETTING_COLUMN_TYPE_CHOICE: _ClassVar[SettingColumnType]
    SETTING_COLUMN_TYPE_EXTERNAL_ACCOUNT: _ClassVar[SettingColumnType]
    SETTING_COLUMN_TYPE_INSTRUMENT: _ClassVar[SettingColumnType]

class SettingType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SETTING_TYPE_UNSPECIFIED: _ClassVar[SettingType]
    SETTING_TYPE_STRING: _ClassVar[SettingType]
    SETTING_TYPE_INTEGER: _ClassVar[SettingType]
    SETTING_TYPE_BOOLEAN: _ClassVar[SettingType]
    SETTING_TYPE_CHOICE: _ClassVar[SettingType]
    SETTING_TYPE_TABLE: _ClassVar[SettingType]

class FigureState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    FIGURE_STATE_UNSPECIFIED: _ClassVar[FigureState]
    FIGURE_STATE_OK: _ClassVar[FigureState]
    FIGURE_STATE_WARN: _ClassVar[FigureState]
    FIGURE_STATE_ERROR: _ClassVar[FigureState]

class ProvenanceKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PROVENANCE_KIND_UNSPECIFIED: _ClassVar[ProvenanceKind]
    PROVENANCE_KIND_REPORTED: _ClassVar[ProvenanceKind]
    PROVENANCE_KIND_SECOND_SOURCE: _ClassVar[ProvenanceKind]
    PROVENANCE_KIND_SUPPLIED: _ClassVar[ProvenanceKind]
    PROVENANCE_KIND_DERIVED: _ClassVar[ProvenanceKind]
    PROVENANCE_KIND_COMPUTED: _ClassVar[ProvenanceKind]

class DateRuleKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DATE_RULE_KIND_UNSPECIFIED: _ClassVar[DateRuleKind]
    DATE_RULE_KIND_SETTLEMENT: _ClassVar[DateRuleKind]
    DATE_RULE_KIND_SPOT: _ClassVar[DateRuleKind]

class StatementKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    STATEMENT_KIND_UNSPECIFIED: _ClassVar[StatementKind]
    STATEMENT_KIND_PAGE: _ClassVar[StatementKind]
    STATEMENT_KIND_ACT: _ClassVar[StatementKind]
    STATEMENT_KIND_SCOPE: _ClassVar[StatementKind]

class MoveOutcome(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    MOVE_OUTCOME_UNSPECIFIED: _ClassVar[MoveOutcome]
    MOVE_OUTCOME_ARCHIVED: _ClassVar[MoveOutcome]
    MOVE_OUTCOME_RESTORED: _ClassVar[MoveOutcome]
    MOVE_OUTCOME_RETURNED: _ClassVar[MoveOutcome]
    MOVE_OUTCOME_DELETED: _ClassVar[MoveOutcome]

class TicketKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TICKET_KIND_UNSPECIFIED: _ClassVar[TicketKind]
    TICKET_KIND_DEFECT: _ClassVar[TicketKind]
    TICKET_KIND_DISCREPANCY: _ClassVar[TicketKind]
    TICKET_KIND_REQUEST: _ClassVar[TicketKind]
    TICKET_KIND_QUESTION: _ClassVar[TicketKind]

class TicketState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TICKET_STATE_UNSPECIFIED: _ClassVar[TicketState]
    TICKET_STATE_OPEN: _ClassVar[TicketState]
    TICKET_STATE_RESOLVED: _ClassVar[TicketState]
    TICKET_STATE_CLOSED: _ClassVar[TicketState]

class TicketResolution(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TICKET_RESOLUTION_UNSPECIFIED: _ClassVar[TicketResolution]
    TICKET_RESOLUTION_NOTE: _ClassVar[TicketResolution]
    TICKET_RESOLUTION_ANSWER: _ClassVar[TicketResolution]
    TICKET_RESOLUTION_VERSION: _ClassVar[TicketResolution]
    TICKET_RESOLUTION_WITHDRAWN: _ClassVar[TicketResolution]
    TICKET_RESOLUTION_DUPLICATE: _ClassVar[TicketResolution]
    TICKET_RESOLUTION_NOT_A_PROBLEM: _ClassVar[TicketResolution]

class TicketNoteKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TICKET_NOTE_KIND_UNSPECIFIED: _ClassVar[TicketNoteKind]
    TICKET_NOTE_KIND_NOTE: _ClassVar[TicketNoteKind]
    TICKET_NOTE_KIND_ADVICE: _ClassVar[TicketNoteKind]
    TICKET_NOTE_KIND_ANSWER: _ClassVar[TicketNoteKind]
    TICKET_NOTE_KIND_CHANGE: _ClassVar[TicketNoteKind]

class DeadlineCheck(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DEADLINE_CHECK_UNSPECIFIED: _ClassVar[DeadlineCheck]
    DEADLINE_CHECK_ADMISSION: _ClassVar[DeadlineCheck]
    DEADLINE_CHECK_DEQUEUE: _ClassVar[DeadlineCheck]
    DEADLINE_CHECK_POOL_WAIT: _ClassVar[DeadlineCheck]
    DEADLINE_CHECK_STATEMENT: _ClassVar[DeadlineCheck]
    DEADLINE_CHECK_BEFORE_COMMIT: _ClassVar[DeadlineCheck]
    DEADLINE_CHECK_LANE_EXPIRY: _ClassVar[DeadlineCheck]

class TradingInstructionValue(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TRADING_INSTRUCTION_VALUE_UNSPECIFIED: _ClassVar[TradingInstructionValue]
    TRADING_INSTRUCTION_VALUE_ACTIVE: _ClassVar[TradingInstructionValue]
    TRADING_INSTRUCTION_VALUE_PAUSE: _ClassVar[TradingInstructionValue]
    TRADING_INSTRUCTION_VALUE_STOP: _ClassVar[TradingInstructionValue]

class SetterLevel(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SETTER_LEVEL_UNSPECIFIED: _ClassVar[SetterLevel]
    SETTER_LEVEL_DEPLOYMENT_ADMIN: _ClassVar[SetterLevel]
    SETTER_LEVEL_PLUGIN_ADMIN: _ClassVar[SetterLevel]

class RefusalReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    REFUSAL_REASON_UNSPECIFIED: _ClassVar[RefusalReason]
    REFUSAL_REASON_EXTERNAL_ACCOUNT_NOT_LINKED: _ClassVar[RefusalReason]
    REFUSAL_REASON_ACTOR_REQUIRED: _ClassVar[RefusalReason]
    REFUSAL_REASON_REASON_REQUIRED: _ClassVar[RefusalReason]
    REFUSAL_REASON_OPENING_BALANCE_RECORDED: _ClassVar[RefusalReason]
    REFUSAL_REASON_NO_OPENING_BALANCE: _ClassVar[RefusalReason]
    REFUSAL_REASON_BEFORE_OPENING_BALANCE: _ClassVar[RefusalReason]
    REFUSAL_REASON_LOTS_UNBALANCED: _ClassVar[RefusalReason]
    REFUSAL_REASON_BREAK_STATE: _ClassVar[RefusalReason]
    REFUSAL_REASON_LATER_ENTRIES_STAND: _ClassVar[RefusalReason]
    REFUSAL_REASON_IDEMPOTENCY_CONFLICT: _ClassVar[RefusalReason]
    REFUSAL_REASON_INCOMPLETE: _ClassVar[RefusalReason]
    REFUSAL_REASON_IDENTIFIER_HELD: _ClassVar[RefusalReason]
    REFUSAL_REASON_RECORD_CHANGED: _ClassVar[RefusalReason]
    REFUSAL_REASON_REFERENCE_UNAVAILABLE: _ClassVar[RefusalReason]
    REFUSAL_REASON_WITHIN_HOLD: _ClassVar[RefusalReason]
    REFUSAL_REASON_ACCOUNT_NOT_LINKABLE: _ClassVar[RefusalReason]
    REFUSAL_REASON_ALLOCATION_UNBALANCED: _ClassVar[RefusalReason]
    REFUSAL_REASON_APPROVAL_REQUIRED: _ClassVar[RefusalReason]
    REFUSAL_REASON_CHECK_BLOCKS: _ClassVar[RefusalReason]
    REFUSAL_REASON_CLAIMED: _ClassVar[RefusalReason]
    REFUSAL_REASON_ORDER_STATE: _ClassVar[RefusalReason]
    REFUSAL_REASON_IDENTIFIER_IN_USE: _ClassVar[RefusalReason]
    REFUSAL_REASON_CONNECTIVITY_NOT_ALLOWED: _ClassVar[RefusalReason]
    REFUSAL_REASON_CONNECTIVITY_LINKED: _ClassVar[RefusalReason]
    REFUSAL_REASON_QUANTITY_EXCEEDS_ORDER: _ClassVar[RefusalReason]
    REFUSAL_REASON_EXECUTION_STATE: _ClassVar[RefusalReason]
    REFUSAL_REASON_EXECUTIONS_DIFFER: _ClassVar[RefusalReason]
    REFUSAL_REASON_BOOKING_UNBALANCED: _ClassVar[RefusalReason]
    REFUSAL_REASON_ACCOUNT_NOT_INSTRUCTED: _ClassVar[RefusalReason]
    REFUSAL_REASON_LOCAL_RECORD_NOT_ALLOWED: _ClassVar[RefusalReason]
    REFUSAL_REASON_AGENT_LIVE_ORDER: _ClassVar[RefusalReason]
    REFUSAL_REASON_OVERLOADED: _ClassVar[RefusalReason]
    REFUSAL_REASON_RATE_LIMITED: _ClassVar[RefusalReason]
    REFUSAL_REASON_SHARD_FENCED: _ClassVar[RefusalReason]
    REFUSAL_REASON_NOT_THE_OWNER: _ClassVar[RefusalReason]
    REFUSAL_REASON_OUTCOME_NOT_KNOWN: _ClassVar[RefusalReason]
    REFUSAL_REASON_DEADLINE_PASSED: _ClassVar[RefusalReason]
    REFUSAL_REASON_OUT_OF_SEQUENCE: _ClassVar[RefusalReason]
    REFUSAL_REASON_TOO_WIDE: _ClassVar[RefusalReason]
    REFUSAL_REASON_DATABASE_UNAVAILABLE: _ClassVar[RefusalReason]
    REFUSAL_REASON_BEFORE_RETENTION: _ClassVar[RefusalReason]
    REFUSAL_REASON_NOT_ENOUGH_STANDBYS: _ClassVar[RefusalReason]
    REFUSAL_REASON_SENDER_MISMATCH: _ClassVar[RefusalReason]
    REFUSAL_REASON_CORE_ONLY_FIELD: _ClassVar[RefusalReason]
    REFUSAL_REASON_KEPT_STATE_CHANGED: _ClassVar[RefusalReason]
    REFUSAL_REASON_ACTOR_MISMATCH: _ClassVar[RefusalReason]
    REFUSAL_REASON_OUTSIDE_THE_ACT: _ClassVar[RefusalReason]
    REFUSAL_REASON_ASSERTION_REFUSED: _ClassVar[RefusalReason]
    REFUSAL_REASON_SCOPE_NOT_PROVEN: _ClassVar[RefusalReason]
    REFUSAL_REASON_SEND_UNRESOLVED: _ClassVar[RefusalReason]
    REFUSAL_REASON_TRADING_INSTRUCTION: _ClassVar[RefusalReason]
    REFUSAL_REASON_SECOND_PAIR_REQUIRED: _ClassVar[RefusalReason]
    REFUSAL_REASON_MAKER_IS_CHECKER: _ClassVar[RefusalReason]
    REFUSAL_REASON_AGENTS_MAY_NOT: _ClassVar[RefusalReason]
    REFUSAL_REASON_EXECUTION_ID_SOURCE_CHANGED: _ClassVar[RefusalReason]
    REFUSAL_REASON_ENTRY_UNBALANCED: _ClassVar[RefusalReason]
    REFUSAL_REASON_RESTORE_NOT_CHECKED: _ClassVar[RefusalReason]
    REFUSAL_REASON_DELEGATION_REQUIRED: _ClassVar[RefusalReason]
    REFUSAL_REASON_WRITER_FENCED: _ClassVar[RefusalReason]

class PreparedCallState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PREPARED_CALL_STATE_UNSPECIFIED: _ClassVar[PreparedCallState]
    PREPARED_CALL_STATE_PREPARED: _ClassVar[PreparedCallState]
    PREPARED_CALL_STATE_SHARED: _ClassVar[PreparedCallState]
    PREPARED_CALL_STATE_MADE: _ClassVar[PreparedCallState]
    PREPARED_CALL_STATE_CHANGED: _ClassVar[PreparedCallState]
    PREPARED_CALL_STATE_DISCARDED: _ClassVar[PreparedCallState]
    PREPARED_CALL_STATE_WITHDRAWN: _ClassVar[PreparedCallState]
    PREPARED_CALL_STATE_LAPSED: _ClassVar[PreparedCallState]

class DataUse(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DATA_USE_UNSPECIFIED: _ClassVar[DataUse]
    DATA_USE_PERSONAL: _ClassVar[DataUse]
    DATA_USE_COMMERCIAL: _ClassVar[DataUse]

class ClockSource(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CLOCK_SOURCE_UNSPECIFIED: _ClassVar[ClockSource]
    CLOCK_SOURCE_SYSTEM: _ClassVar[ClockSource]
    CLOCK_SOURCE_REPLAY: _ClassVar[ClockSource]
GAP_RECOVERY_UNSPECIFIED: GapRecovery
GAP_RECOVERY_BACKFILL: GapRecovery
GAP_RECOVERY_STREAM_ONLY: GapRecovery
GAP_RECOVERY_NONE: GapRecovery
PRICE_SOURCE_CLASS_UNSPECIFIED: PriceSourceClass
PRICE_SOURCE_CLASS_TRADED: PriceSourceClass
PRICE_SOURCE_CLASS_FIRM_QUOTE: PriceSourceClass
PRICE_SOURCE_CLASS_COMPOSITE: PriceSourceClass
PRICE_SOURCE_CLASS_EVALUATED: PriceSourceClass
OBSERVATION_MODE_UNSPECIFIED: ObservationMode
OBSERVATION_MODE_PULL: ObservationMode
OBSERVATION_MODE_PUSH: ObservationMode
OBSERVATION_MODE_STREAM: ObservationMode
ACCESS_BASIS_UNSPECIFIED: AccessBasis
ACCESS_BASIS_LICENSED: AccessBasis
ACCESS_BASIS_OPEN: AccessBasis
ACCESS_BASIS_PUBLIC_DOMAIN: AccessBasis
TIMELINESS_UNSPECIFIED: Timeliness
TIMELINESS_REAL_TIME: Timeliness
TIMELINESS_DELAYED: Timeliness
TIMELINESS_END_OF_DAY: Timeliness
TIMELINESS_HISTORICAL: Timeliness
LICENCE_METER_UNSPECIFIED: LicenceMeter
LICENCE_METER_DISPLAY: LicenceMeter
LICENCE_METER_NON_DISPLAY: LicenceMeter
LICENCE_METER_ENTERPRISE: LicenceMeter
DISPLAY_UNIT_UNSPECIFIED: DisplayUnit
DISPLAY_UNIT_PERSON: DisplayUnit
DISPLAY_UNIT_DEVICE: DisplayUnit
COUNT_BASIS_UNSPECIFIED: CountBasis
COUNT_BASIS_SERVED: CountBasis
COUNT_BASIS_ENTITLED: CountBasis
PROFESSIONAL_DEFINITION_UNSPECIFIED: ProfessionalDefinition
PROFESSIONAL_DEFINITION_STANDARD: ProfessionalDefinition
PROFESSIONAL_DEFINITION_VENDOR: ProfessionalDefinition
NON_DISPLAY_CATEGORY_UNSPECIFIED: NonDisplayCategory
NON_DISPLAY_CATEGORY_TRADING_PLATFORM: NonDisplayCategory
NON_DISPLAY_CATEGORY_AUTOMATED_TRADING: NonDisplayCategory
NON_DISPLAY_CATEGORY_INTERNAL: NonDisplayCategory
NON_DISPLAY_CATEGORY_FOR_CLIENTS: NonDisplayCategory
NON_DISPLAY_COUNT_UNSPECIFIED: NonDisplayCount
NON_DISPLAY_COUNT_PER_PLUGIN: NonDisplayCount
NON_DISPLAY_COUNT_PER_CATEGORY: NonDisplayCount
ENTERPRISE_REPLACES_UNSPECIFIED: EnterpriseReplaces
ENTERPRISE_REPLACES_DISPLAY_PROFESSIONAL: EnterpriseReplaces
ENTERPRISE_REPLACES_DISPLAY_NON_PROFESSIONAL: EnterpriseReplaces
ENTERPRISE_REPLACES_NON_DISPLAY: EnterpriseReplaces
ENTERPRISE_FORM_UNSPECIFIED: EnterpriseForm
ENTERPRISE_FORM_FLAT: EnterpriseForm
ENTERPRISE_FORM_CAP: EnterpriseForm
ENTERPRISE_SCOPE_UNSPECIFIED: EnterpriseScope
ENTERPRISE_SCOPE_DEPLOYMENT: EnterpriseScope
DERIVED_USE_UNSPECIFIED: DerivedUse
DERIVED_USE_NOT_RESTRICTED: DerivedUse
DERIVED_USE_INTERNAL_ONLY: DerivedUse
DERIVED_USE_REDISTRIBUTION_NEEDS_LICENCE: DerivedUse
REDISTRIBUTION_UNSPECIFIED: Redistribution
REDISTRIBUTION_NOT_ALLOWED: Redistribution
REDISTRIBUTION_LICENCE_REQUIRED: Redistribution
REDISTRIBUTION_ALLOWED_WITH_ATTRIBUTION: Redistribution
OUTSIDE_COMPUTATION_UNSPECIFIED: OutsideComputation
OUTSIDE_COMPUTATION_ALLOWED: OutsideComputation
OUTSIDE_COMPUTATION_PER_REQUEST_NO_RETENTION: OutsideComputation
OUTSIDE_COMPUTATION_NOT_ALLOWED: OutsideComputation
PROHIBITED_USE_UNSPECIFIED: ProhibitedUse
PROHIBITED_USE_MODEL_TRAINING: ProhibitedUse
PROHIBITED_USE_REPLICATE_SERVICE: ProhibitedUse
PROHIBITED_USE_INDEX_CREATION: ProhibitedUse
COPYRIGHT_CLASS_UNSPECIFIED: CopyrightClass
COPYRIGHT_CLASS_PUBLIC_DOMAIN: CopyrightClass
COPYRIGHT_CLASS_COPYRIGHT_CITATION_REQUIRED: CopyrightClass
COPYRIGHT_CLASS_COPYRIGHT_PREAPPROVAL_REQUIRED: CopyrightClass
REPORT_CADENCE_UNSPECIFIED: ReportCadence
REPORT_CADENCE_NONE: ReportCadence
REPORT_CADENCE_MONTHLY: ReportCadence
REPORT_CADENCE_ANNUAL_DECLARATION: ReportCadence
REPORT_CADENCE_ON_CHANGE: ReportCadence
NOT_CARRIED_REASON_UNSPECIFIED: NotCarriedReason
NOT_CARRIED_REASON_NO_CONTRACT_MEANING: NotCarriedReason
NOT_CARRIED_REASON_NOT_CONVERTED: NotCarriedReason
ACCESS_LEVEL_UNSPECIFIED: AccessLevel
ACCESS_LEVEL_READ: AccessLevel
ACCESS_LEVEL_WRITE: AccessLevel
ACCESS_LEVEL_ADMIN: AccessLevel
SETTING_COLUMN_TYPE_UNSPECIFIED: SettingColumnType
SETTING_COLUMN_TYPE_TEXT: SettingColumnType
SETTING_COLUMN_TYPE_INTEGER: SettingColumnType
SETTING_COLUMN_TYPE_DECIMAL: SettingColumnType
SETTING_COLUMN_TYPE_DATE: SettingColumnType
SETTING_COLUMN_TYPE_CHOICE: SettingColumnType
SETTING_COLUMN_TYPE_EXTERNAL_ACCOUNT: SettingColumnType
SETTING_COLUMN_TYPE_INSTRUMENT: SettingColumnType
SETTING_TYPE_UNSPECIFIED: SettingType
SETTING_TYPE_STRING: SettingType
SETTING_TYPE_INTEGER: SettingType
SETTING_TYPE_BOOLEAN: SettingType
SETTING_TYPE_CHOICE: SettingType
SETTING_TYPE_TABLE: SettingType
FIGURE_STATE_UNSPECIFIED: FigureState
FIGURE_STATE_OK: FigureState
FIGURE_STATE_WARN: FigureState
FIGURE_STATE_ERROR: FigureState
PROVENANCE_KIND_UNSPECIFIED: ProvenanceKind
PROVENANCE_KIND_REPORTED: ProvenanceKind
PROVENANCE_KIND_SECOND_SOURCE: ProvenanceKind
PROVENANCE_KIND_SUPPLIED: ProvenanceKind
PROVENANCE_KIND_DERIVED: ProvenanceKind
PROVENANCE_KIND_COMPUTED: ProvenanceKind
DATE_RULE_KIND_UNSPECIFIED: DateRuleKind
DATE_RULE_KIND_SETTLEMENT: DateRuleKind
DATE_RULE_KIND_SPOT: DateRuleKind
STATEMENT_KIND_UNSPECIFIED: StatementKind
STATEMENT_KIND_PAGE: StatementKind
STATEMENT_KIND_ACT: StatementKind
STATEMENT_KIND_SCOPE: StatementKind
MOVE_OUTCOME_UNSPECIFIED: MoveOutcome
MOVE_OUTCOME_ARCHIVED: MoveOutcome
MOVE_OUTCOME_RESTORED: MoveOutcome
MOVE_OUTCOME_RETURNED: MoveOutcome
MOVE_OUTCOME_DELETED: MoveOutcome
TICKET_KIND_UNSPECIFIED: TicketKind
TICKET_KIND_DEFECT: TicketKind
TICKET_KIND_DISCREPANCY: TicketKind
TICKET_KIND_REQUEST: TicketKind
TICKET_KIND_QUESTION: TicketKind
TICKET_STATE_UNSPECIFIED: TicketState
TICKET_STATE_OPEN: TicketState
TICKET_STATE_RESOLVED: TicketState
TICKET_STATE_CLOSED: TicketState
TICKET_RESOLUTION_UNSPECIFIED: TicketResolution
TICKET_RESOLUTION_NOTE: TicketResolution
TICKET_RESOLUTION_ANSWER: TicketResolution
TICKET_RESOLUTION_VERSION: TicketResolution
TICKET_RESOLUTION_WITHDRAWN: TicketResolution
TICKET_RESOLUTION_DUPLICATE: TicketResolution
TICKET_RESOLUTION_NOT_A_PROBLEM: TicketResolution
TICKET_NOTE_KIND_UNSPECIFIED: TicketNoteKind
TICKET_NOTE_KIND_NOTE: TicketNoteKind
TICKET_NOTE_KIND_ADVICE: TicketNoteKind
TICKET_NOTE_KIND_ANSWER: TicketNoteKind
TICKET_NOTE_KIND_CHANGE: TicketNoteKind
DEADLINE_CHECK_UNSPECIFIED: DeadlineCheck
DEADLINE_CHECK_ADMISSION: DeadlineCheck
DEADLINE_CHECK_DEQUEUE: DeadlineCheck
DEADLINE_CHECK_POOL_WAIT: DeadlineCheck
DEADLINE_CHECK_STATEMENT: DeadlineCheck
DEADLINE_CHECK_BEFORE_COMMIT: DeadlineCheck
DEADLINE_CHECK_LANE_EXPIRY: DeadlineCheck
TRADING_INSTRUCTION_VALUE_UNSPECIFIED: TradingInstructionValue
TRADING_INSTRUCTION_VALUE_ACTIVE: TradingInstructionValue
TRADING_INSTRUCTION_VALUE_PAUSE: TradingInstructionValue
TRADING_INSTRUCTION_VALUE_STOP: TradingInstructionValue
SETTER_LEVEL_UNSPECIFIED: SetterLevel
SETTER_LEVEL_DEPLOYMENT_ADMIN: SetterLevel
SETTER_LEVEL_PLUGIN_ADMIN: SetterLevel
REFUSAL_REASON_UNSPECIFIED: RefusalReason
REFUSAL_REASON_EXTERNAL_ACCOUNT_NOT_LINKED: RefusalReason
REFUSAL_REASON_ACTOR_REQUIRED: RefusalReason
REFUSAL_REASON_REASON_REQUIRED: RefusalReason
REFUSAL_REASON_OPENING_BALANCE_RECORDED: RefusalReason
REFUSAL_REASON_NO_OPENING_BALANCE: RefusalReason
REFUSAL_REASON_BEFORE_OPENING_BALANCE: RefusalReason
REFUSAL_REASON_LOTS_UNBALANCED: RefusalReason
REFUSAL_REASON_BREAK_STATE: RefusalReason
REFUSAL_REASON_LATER_ENTRIES_STAND: RefusalReason
REFUSAL_REASON_IDEMPOTENCY_CONFLICT: RefusalReason
REFUSAL_REASON_INCOMPLETE: RefusalReason
REFUSAL_REASON_IDENTIFIER_HELD: RefusalReason
REFUSAL_REASON_RECORD_CHANGED: RefusalReason
REFUSAL_REASON_REFERENCE_UNAVAILABLE: RefusalReason
REFUSAL_REASON_WITHIN_HOLD: RefusalReason
REFUSAL_REASON_ACCOUNT_NOT_LINKABLE: RefusalReason
REFUSAL_REASON_ALLOCATION_UNBALANCED: RefusalReason
REFUSAL_REASON_APPROVAL_REQUIRED: RefusalReason
REFUSAL_REASON_CHECK_BLOCKS: RefusalReason
REFUSAL_REASON_CLAIMED: RefusalReason
REFUSAL_REASON_ORDER_STATE: RefusalReason
REFUSAL_REASON_IDENTIFIER_IN_USE: RefusalReason
REFUSAL_REASON_CONNECTIVITY_NOT_ALLOWED: RefusalReason
REFUSAL_REASON_CONNECTIVITY_LINKED: RefusalReason
REFUSAL_REASON_QUANTITY_EXCEEDS_ORDER: RefusalReason
REFUSAL_REASON_EXECUTION_STATE: RefusalReason
REFUSAL_REASON_EXECUTIONS_DIFFER: RefusalReason
REFUSAL_REASON_BOOKING_UNBALANCED: RefusalReason
REFUSAL_REASON_ACCOUNT_NOT_INSTRUCTED: RefusalReason
REFUSAL_REASON_LOCAL_RECORD_NOT_ALLOWED: RefusalReason
REFUSAL_REASON_AGENT_LIVE_ORDER: RefusalReason
REFUSAL_REASON_OVERLOADED: RefusalReason
REFUSAL_REASON_RATE_LIMITED: RefusalReason
REFUSAL_REASON_SHARD_FENCED: RefusalReason
REFUSAL_REASON_NOT_THE_OWNER: RefusalReason
REFUSAL_REASON_OUTCOME_NOT_KNOWN: RefusalReason
REFUSAL_REASON_DEADLINE_PASSED: RefusalReason
REFUSAL_REASON_OUT_OF_SEQUENCE: RefusalReason
REFUSAL_REASON_TOO_WIDE: RefusalReason
REFUSAL_REASON_DATABASE_UNAVAILABLE: RefusalReason
REFUSAL_REASON_BEFORE_RETENTION: RefusalReason
REFUSAL_REASON_NOT_ENOUGH_STANDBYS: RefusalReason
REFUSAL_REASON_SENDER_MISMATCH: RefusalReason
REFUSAL_REASON_CORE_ONLY_FIELD: RefusalReason
REFUSAL_REASON_KEPT_STATE_CHANGED: RefusalReason
REFUSAL_REASON_ACTOR_MISMATCH: RefusalReason
REFUSAL_REASON_OUTSIDE_THE_ACT: RefusalReason
REFUSAL_REASON_ASSERTION_REFUSED: RefusalReason
REFUSAL_REASON_SCOPE_NOT_PROVEN: RefusalReason
REFUSAL_REASON_SEND_UNRESOLVED: RefusalReason
REFUSAL_REASON_TRADING_INSTRUCTION: RefusalReason
REFUSAL_REASON_SECOND_PAIR_REQUIRED: RefusalReason
REFUSAL_REASON_MAKER_IS_CHECKER: RefusalReason
REFUSAL_REASON_AGENTS_MAY_NOT: RefusalReason
REFUSAL_REASON_EXECUTION_ID_SOURCE_CHANGED: RefusalReason
REFUSAL_REASON_ENTRY_UNBALANCED: RefusalReason
REFUSAL_REASON_RESTORE_NOT_CHECKED: RefusalReason
REFUSAL_REASON_DELEGATION_REQUIRED: RefusalReason
REFUSAL_REASON_WRITER_FENCED: RefusalReason
PREPARED_CALL_STATE_UNSPECIFIED: PreparedCallState
PREPARED_CALL_STATE_PREPARED: PreparedCallState
PREPARED_CALL_STATE_SHARED: PreparedCallState
PREPARED_CALL_STATE_MADE: PreparedCallState
PREPARED_CALL_STATE_CHANGED: PreparedCallState
PREPARED_CALL_STATE_DISCARDED: PreparedCallState
PREPARED_CALL_STATE_WITHDRAWN: PreparedCallState
PREPARED_CALL_STATE_LAPSED: PreparedCallState
DATA_USE_UNSPECIFIED: DataUse
DATA_USE_PERSONAL: DataUse
DATA_USE_COMMERCIAL: DataUse
CLOCK_SOURCE_UNSPECIFIED: ClockSource
CLOCK_SOURCE_SYSTEM: ClockSource
CLOCK_SOURCE_REPLAY: ClockSource

class RegisterRequest(_message.Message):
    __slots__ = ("schema_version", "interface", "settings", "reads_external_accounts", "declaration", "tools")
    SCHEMA_VERSION_FIELD_NUMBER: _ClassVar[int]
    INTERFACE_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    READS_EXTERNAL_ACCOUNTS_FIELD_NUMBER: _ClassVar[int]
    DECLARATION_FIELD_NUMBER: _ClassVar[int]
    TOOLS_FIELD_NUMBER: _ClassVar[int]
    schema_version: str
    interface: InterfaceDeclaration
    settings: _containers.RepeatedCompositeFieldContainer[SettingDeclaration]
    reads_external_accounts: bool
    declaration: PluginDeclaration
    tools: _containers.RepeatedCompositeFieldContainer[ToolDeclaration]
    def __init__(self, schema_version: _Optional[str] = ..., interface: _Optional[_Union[InterfaceDeclaration, _Mapping]] = ..., settings: _Optional[_Iterable[_Union[SettingDeclaration, _Mapping]]] = ..., reads_external_accounts: bool = ..., declaration: _Optional[_Union[PluginDeclaration, _Mapping]] = ..., tools: _Optional[_Iterable[_Union[ToolDeclaration, _Mapping]]] = ...) -> None: ...

class ToolDeclaration(_message.Message):
    __slots__ = ("name", "title", "description", "method", "path", "levels", "reads", "input_schema", "output_schema", "roles", "checked_by", "accounts", "made_on", "sends", "records")
    NAME_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    METHOD_FIELD_NUMBER: _ClassVar[int]
    PATH_FIELD_NUMBER: _ClassVar[int]
    LEVELS_FIELD_NUMBER: _ClassVar[int]
    READS_FIELD_NUMBER: _ClassVar[int]
    INPUT_SCHEMA_FIELD_NUMBER: _ClassVar[int]
    OUTPUT_SCHEMA_FIELD_NUMBER: _ClassVar[int]
    ROLES_FIELD_NUMBER: _ClassVar[int]
    CHECKED_BY_FIELD_NUMBER: _ClassVar[int]
    ACCOUNTS_FIELD_NUMBER: _ClassVar[int]
    MADE_ON_FIELD_NUMBER: _ClassVar[int]
    SENDS_FIELD_NUMBER: _ClassVar[int]
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    name: str
    title: str
    description: str
    method: str
    path: str
    levels: _containers.RepeatedScalarFieldContainer[AccessLevel]
    reads: bool
    input_schema: str
    output_schema: str
    roles: _containers.RepeatedScalarFieldContainer[str]
    checked_by: str
    accounts: _containers.RepeatedScalarFieldContainer[str]
    made_on: str
    sends: _containers.RepeatedScalarFieldContainer[str]
    records: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, name: _Optional[str] = ..., title: _Optional[str] = ..., description: _Optional[str] = ..., method: _Optional[str] = ..., path: _Optional[str] = ..., levels: _Optional[_Iterable[_Union[AccessLevel, str]]] = ..., reads: bool = ..., input_schema: _Optional[str] = ..., output_schema: _Optional[str] = ..., roles: _Optional[_Iterable[str]] = ..., checked_by: _Optional[str] = ..., accounts: _Optional[_Iterable[str]] = ..., made_on: _Optional[str] = ..., sends: _Optional[_Iterable[str]] = ..., records: _Optional[_Iterable[str]] = ...) -> None: ...

class PluginDeclaration(_message.Message):
    __slots__ = ("secret_settings", "not_carried", "storage", "catalogue", "algorithms", "settings", "interface", "tools", "reads_external_accounts", "documentation", "affirmation_deadline", "pricing_models", "most_shards", "agent", "egress_hosts")
    SECRET_SETTINGS_FIELD_NUMBER: _ClassVar[int]
    NOT_CARRIED_FIELD_NUMBER: _ClassVar[int]
    STORAGE_FIELD_NUMBER: _ClassVar[int]
    CATALOGUE_FIELD_NUMBER: _ClassVar[int]
    ALGORITHMS_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    INTERFACE_FIELD_NUMBER: _ClassVar[int]
    TOOLS_FIELD_NUMBER: _ClassVar[int]
    READS_EXTERNAL_ACCOUNTS_FIELD_NUMBER: _ClassVar[int]
    DOCUMENTATION_FIELD_NUMBER: _ClassVar[int]
    AFFIRMATION_DEADLINE_FIELD_NUMBER: _ClassVar[int]
    PRICING_MODELS_FIELD_NUMBER: _ClassVar[int]
    MOST_SHARDS_FIELD_NUMBER: _ClassVar[int]
    AGENT_FIELD_NUMBER: _ClassVar[int]
    EGRESS_HOSTS_FIELD_NUMBER: _ClassVar[int]
    secret_settings: _containers.RepeatedScalarFieldContainer[str]
    not_carried: _containers.RepeatedCompositeFieldContainer[NotCarried]
    storage: StorageDeclaration
    catalogue: Catalogue
    algorithms: _containers.RepeatedCompositeFieldContainer[AlgorithmDeclaration]
    settings: _containers.RepeatedCompositeFieldContainer[SettingDeclaration]
    interface: InterfaceDeclaration
    tools: _containers.RepeatedCompositeFieldContainer[ToolDeclaration]
    reads_external_accounts: bool
    documentation: _containers.RepeatedCompositeFieldContainer[DocumentationSection]
    affirmation_deadline: int
    pricing_models: _containers.RepeatedCompositeFieldContainer[PricingModelDeclaration]
    most_shards: int
    agent: AgentDeclaration
    egress_hosts: _containers.RepeatedCompositeFieldContainer[EgressHost]
    def __init__(self, secret_settings: _Optional[_Iterable[str]] = ..., not_carried: _Optional[_Iterable[_Union[NotCarried, _Mapping]]] = ..., storage: _Optional[_Union[StorageDeclaration, _Mapping]] = ..., catalogue: _Optional[_Union[Catalogue, _Mapping]] = ..., algorithms: _Optional[_Iterable[_Union[AlgorithmDeclaration, _Mapping]]] = ..., settings: _Optional[_Iterable[_Union[SettingDeclaration, _Mapping]]] = ..., interface: _Optional[_Union[InterfaceDeclaration, _Mapping]] = ..., tools: _Optional[_Iterable[_Union[ToolDeclaration, _Mapping]]] = ..., reads_external_accounts: bool = ..., documentation: _Optional[_Iterable[_Union[DocumentationSection, _Mapping]]] = ..., affirmation_deadline: _Optional[int] = ..., pricing_models: _Optional[_Iterable[_Union[PricingModelDeclaration, _Mapping]]] = ..., most_shards: _Optional[int] = ..., agent: _Optional[_Union[AgentDeclaration, _Mapping]] = ..., egress_hosts: _Optional[_Iterable[_Union[EgressHost, _Mapping]]] = ...) -> None: ...

class AgentDeclaration(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class EgressHost(_message.Message):
    __slots__ = ("host", "ports", "purpose", "from_setting")
    HOST_FIELD_NUMBER: _ClassVar[int]
    PORTS_FIELD_NUMBER: _ClassVar[int]
    PURPOSE_FIELD_NUMBER: _ClassVar[int]
    FROM_SETTING_FIELD_NUMBER: _ClassVar[int]
    host: str
    ports: _containers.RepeatedScalarFieldContainer[int]
    purpose: str
    from_setting: str
    def __init__(self, host: _Optional[str] = ..., ports: _Optional[_Iterable[int]] = ..., purpose: _Optional[str] = ..., from_setting: _Optional[str] = ...) -> None: ...

class PricingModelDeclaration(_message.Message):
    __slots__ = ("model_id", "model_version")
    MODEL_ID_FIELD_NUMBER: _ClassVar[int]
    MODEL_VERSION_FIELD_NUMBER: _ClassVar[int]
    model_id: str
    model_version: int
    def __init__(self, model_id: _Optional[str] = ..., model_version: _Optional[int] = ...) -> None: ...

class DocumentationSection(_message.Message):
    __slots__ = ("name", "digest", "bytes")
    NAME_FIELD_NUMBER: _ClassVar[int]
    DIGEST_FIELD_NUMBER: _ClassVar[int]
    BYTES_FIELD_NUMBER: _ClassVar[int]
    name: str
    digest: str
    bytes: int
    def __init__(self, name: _Optional[str] = ..., digest: _Optional[str] = ..., bytes: _Optional[int] = ...) -> None: ...

class AlgorithmDeclaration(_message.Message):
    __slots__ = ("algorithm_id", "description")
    ALGORITHM_ID_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    algorithm_id: str
    description: str
    def __init__(self, algorithm_id: _Optional[str] = ..., description: _Optional[str] = ...) -> None: ...

class Catalogue(_message.Message):
    __slots__ = ("datasets",)
    DATASETS_FIELD_NUMBER: _ClassVar[int]
    datasets: _containers.RepeatedCompositeFieldContainer[DatasetDeclaration]
    def __init__(self, datasets: _Optional[_Iterable[_Union[DatasetDeclaration, _Mapping]]] = ...) -> None: ...

class DatasetDeclaration(_message.Message):
    __slots__ = ("key", "vendor", "aggregator", "data_types", "modes", "cadence", "history", "day_time_zone", "day_end_minute", "venue_id", "calendar_id", "declared_delay_ns", "price_source_class", "terms_and_pricing", "sessions_calendar_id", "gap_recovery")
    KEY_FIELD_NUMBER: _ClassVar[int]
    VENDOR_FIELD_NUMBER: _ClassVar[int]
    AGGREGATOR_FIELD_NUMBER: _ClassVar[int]
    DATA_TYPES_FIELD_NUMBER: _ClassVar[int]
    MODES_FIELD_NUMBER: _ClassVar[int]
    CADENCE_FIELD_NUMBER: _ClassVar[int]
    HISTORY_FIELD_NUMBER: _ClassVar[int]
    DAY_TIME_ZONE_FIELD_NUMBER: _ClassVar[int]
    DAY_END_MINUTE_FIELD_NUMBER: _ClassVar[int]
    VENUE_ID_FIELD_NUMBER: _ClassVar[int]
    CALENDAR_ID_FIELD_NUMBER: _ClassVar[int]
    DECLARED_DELAY_NS_FIELD_NUMBER: _ClassVar[int]
    PRICE_SOURCE_CLASS_FIELD_NUMBER: _ClassVar[int]
    TERMS_AND_PRICING_FIELD_NUMBER: _ClassVar[int]
    SESSIONS_CALENDAR_ID_FIELD_NUMBER: _ClassVar[int]
    GAP_RECOVERY_FIELD_NUMBER: _ClassVar[int]
    key: str
    vendor: str
    aggregator: str
    data_types: _containers.RepeatedScalarFieldContainer[str]
    modes: _containers.RepeatedScalarFieldContainer[ObservationMode]
    cadence: int
    history: int
    day_time_zone: str
    day_end_minute: int
    venue_id: str
    calendar_id: str
    declared_delay_ns: int
    price_source_class: PriceSourceClass
    terms_and_pricing: str
    sessions_calendar_id: str
    gap_recovery: GapRecovery
    def __init__(self, key: _Optional[str] = ..., vendor: _Optional[str] = ..., aggregator: _Optional[str] = ..., data_types: _Optional[_Iterable[str]] = ..., modes: _Optional[_Iterable[_Union[ObservationMode, str]]] = ..., cadence: _Optional[int] = ..., history: _Optional[int] = ..., day_time_zone: _Optional[str] = ..., day_end_minute: _Optional[int] = ..., venue_id: _Optional[str] = ..., calendar_id: _Optional[str] = ..., declared_delay_ns: _Optional[int] = ..., price_source_class: _Optional[_Union[PriceSourceClass, str]] = ..., terms_and_pricing: _Optional[str] = ..., sessions_calendar_id: _Optional[str] = ..., gap_recovery: _Optional[_Union[GapRecovery, str]] = ...) -> None: ...

class DatasetLicence(_message.Message):
    __slots__ = ("dataset", "kept", "retention_days", "derived_use", "display", "default_fields", "personal_use", "updated_by", "updated_at_ns", "acting_through_delegation", "client_name", "note", "prepared_call_id", "terms_version", "access_basis", "timeliness", "delay_minutes", "delay_label", "underlying_source", "meters", "display_terms", "non_display", "enterprise", "derived_use_terms", "derived_multi_instrument_free", "derived_creation_is_non_display", "redistribution", "outside_computation", "prohibited_uses", "attribution_required", "attribution_text", "copyright_class", "no_more_restrictive_terms", "not_affiliated_notice", "report_cadence", "report_due_day", "eligibility")
    DATASET_FIELD_NUMBER: _ClassVar[int]
    KEPT_FIELD_NUMBER: _ClassVar[int]
    RETENTION_DAYS_FIELD_NUMBER: _ClassVar[int]
    DERIVED_USE_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    DEFAULT_FIELDS_FIELD_NUMBER: _ClassVar[int]
    PERSONAL_USE_FIELD_NUMBER: _ClassVar[int]
    UPDATED_BY_FIELD_NUMBER: _ClassVar[int]
    UPDATED_AT_NS_FIELD_NUMBER: _ClassVar[int]
    ACTING_THROUGH_DELEGATION_FIELD_NUMBER: _ClassVar[int]
    CLIENT_NAME_FIELD_NUMBER: _ClassVar[int]
    NOTE_FIELD_NUMBER: _ClassVar[int]
    PREPARED_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    TERMS_VERSION_FIELD_NUMBER: _ClassVar[int]
    ACCESS_BASIS_FIELD_NUMBER: _ClassVar[int]
    TIMELINESS_FIELD_NUMBER: _ClassVar[int]
    DELAY_MINUTES_FIELD_NUMBER: _ClassVar[int]
    DELAY_LABEL_FIELD_NUMBER: _ClassVar[int]
    UNDERLYING_SOURCE_FIELD_NUMBER: _ClassVar[int]
    METERS_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_TERMS_FIELD_NUMBER: _ClassVar[int]
    NON_DISPLAY_FIELD_NUMBER: _ClassVar[int]
    ENTERPRISE_FIELD_NUMBER: _ClassVar[int]
    DERIVED_USE_TERMS_FIELD_NUMBER: _ClassVar[int]
    DERIVED_MULTI_INSTRUMENT_FREE_FIELD_NUMBER: _ClassVar[int]
    DERIVED_CREATION_IS_NON_DISPLAY_FIELD_NUMBER: _ClassVar[int]
    REDISTRIBUTION_FIELD_NUMBER: _ClassVar[int]
    OUTSIDE_COMPUTATION_FIELD_NUMBER: _ClassVar[int]
    PROHIBITED_USES_FIELD_NUMBER: _ClassVar[int]
    ATTRIBUTION_REQUIRED_FIELD_NUMBER: _ClassVar[int]
    ATTRIBUTION_TEXT_FIELD_NUMBER: _ClassVar[int]
    COPYRIGHT_CLASS_FIELD_NUMBER: _ClassVar[int]
    NO_MORE_RESTRICTIVE_TERMS_FIELD_NUMBER: _ClassVar[int]
    NOT_AFFILIATED_NOTICE_FIELD_NUMBER: _ClassVar[int]
    REPORT_CADENCE_FIELD_NUMBER: _ClassVar[int]
    REPORT_DUE_DAY_FIELD_NUMBER: _ClassVar[int]
    ELIGIBILITY_FIELD_NUMBER: _ClassVar[int]
    dataset: str
    kept: bool
    retention_days: int
    derived_use: bool
    display: bool
    default_fields: _containers.RepeatedScalarFieldContainer[str]
    personal_use: bool
    updated_by: str
    updated_at_ns: int
    acting_through_delegation: str
    client_name: str
    note: str
    prepared_call_id: str
    terms_version: str
    access_basis: AccessBasis
    timeliness: Timeliness
    delay_minutes: int
    delay_label: str
    underlying_source: str
    meters: _containers.RepeatedScalarFieldContainer[LicenceMeter]
    display_terms: DisplayTerms
    non_display: NonDisplayTerms
    enterprise: EnterpriseTerms
    derived_use_terms: DerivedUse
    derived_multi_instrument_free: bool
    derived_creation_is_non_display: bool
    redistribution: Redistribution
    outside_computation: OutsideComputation
    prohibited_uses: _containers.RepeatedScalarFieldContainer[ProhibitedUse]
    attribution_required: bool
    attribution_text: str
    copyright_class: CopyrightClass
    no_more_restrictive_terms: bool
    not_affiliated_notice: str
    report_cadence: ReportCadence
    report_due_day: int
    eligibility: DataEligibility
    def __init__(self, dataset: _Optional[str] = ..., kept: bool = ..., retention_days: _Optional[int] = ..., derived_use: bool = ..., display: bool = ..., default_fields: _Optional[_Iterable[str]] = ..., personal_use: bool = ..., updated_by: _Optional[str] = ..., updated_at_ns: _Optional[int] = ..., acting_through_delegation: _Optional[str] = ..., client_name: _Optional[str] = ..., note: _Optional[str] = ..., prepared_call_id: _Optional[str] = ..., terms_version: _Optional[str] = ..., access_basis: _Optional[_Union[AccessBasis, str]] = ..., timeliness: _Optional[_Union[Timeliness, str]] = ..., delay_minutes: _Optional[int] = ..., delay_label: _Optional[str] = ..., underlying_source: _Optional[str] = ..., meters: _Optional[_Iterable[_Union[LicenceMeter, str]]] = ..., display_terms: _Optional[_Union[DisplayTerms, _Mapping]] = ..., non_display: _Optional[_Union[NonDisplayTerms, _Mapping]] = ..., enterprise: _Optional[_Union[EnterpriseTerms, _Mapping]] = ..., derived_use_terms: _Optional[_Union[DerivedUse, str]] = ..., derived_multi_instrument_free: bool = ..., derived_creation_is_non_display: bool = ..., redistribution: _Optional[_Union[Redistribution, str]] = ..., outside_computation: _Optional[_Union[OutsideComputation, str]] = ..., prohibited_uses: _Optional[_Iterable[_Union[ProhibitedUse, str]]] = ..., attribution_required: bool = ..., attribution_text: _Optional[str] = ..., copyright_class: _Optional[_Union[CopyrightClass, str]] = ..., no_more_restrictive_terms: bool = ..., not_affiliated_notice: _Optional[str] = ..., report_cadence: _Optional[_Union[ReportCadence, str]] = ..., report_due_day: _Optional[int] = ..., eligibility: _Optional[_Union[DataEligibility, _Mapping]] = ...) -> None: ...

class DisplayTerms(_message.Message):
    __slots__ = ("unit", "count_basis", "professional_split", "professional_definition")
    UNIT_FIELD_NUMBER: _ClassVar[int]
    COUNT_BASIS_FIELD_NUMBER: _ClassVar[int]
    PROFESSIONAL_SPLIT_FIELD_NUMBER: _ClassVar[int]
    PROFESSIONAL_DEFINITION_FIELD_NUMBER: _ClassVar[int]
    unit: DisplayUnit
    count_basis: CountBasis
    professional_split: bool
    professional_definition: ProfessionalDefinition
    def __init__(self, unit: _Optional[_Union[DisplayUnit, str]] = ..., count_basis: _Optional[_Union[CountBasis, str]] = ..., professional_split: bool = ..., professional_definition: _Optional[_Union[ProfessionalDefinition, str]] = ...) -> None: ...

class NonDisplayTerms(_message.Message):
    __slots__ = ("categories", "counts", "personal_exempt")
    CATEGORIES_FIELD_NUMBER: _ClassVar[int]
    COUNTS_FIELD_NUMBER: _ClassVar[int]
    PERSONAL_EXEMPT_FIELD_NUMBER: _ClassVar[int]
    categories: _containers.RepeatedScalarFieldContainer[NonDisplayCategory]
    counts: NonDisplayCount
    personal_exempt: bool
    def __init__(self, categories: _Optional[_Iterable[_Union[NonDisplayCategory, str]]] = ..., counts: _Optional[_Union[NonDisplayCount, str]] = ..., personal_exempt: bool = ...) -> None: ...

class EnterpriseTerms(_message.Message):
    __slots__ = ("replaces", "form", "scope", "reporting_waived")
    REPLACES_FIELD_NUMBER: _ClassVar[int]
    FORM_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    REPORTING_WAIVED_FIELD_NUMBER: _ClassVar[int]
    replaces: _containers.RepeatedScalarFieldContainer[EnterpriseReplaces]
    form: EnterpriseForm
    scope: EnterpriseScope
    reporting_waived: bool
    def __init__(self, replaces: _Optional[_Iterable[_Union[EnterpriseReplaces, str]]] = ..., form: _Optional[_Union[EnterpriseForm, str]] = ..., scope: _Optional[_Union[EnterpriseScope, str]] = ..., reporting_waived: bool = ...) -> None: ...

class NotCarried(_message.Message):
    __slots__ = ("role", "scheme", "name", "reason")
    ROLE_FIELD_NUMBER: _ClassVar[int]
    SCHEME_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    role: str
    scheme: str
    name: str
    reason: NotCarriedReason
    def __init__(self, role: _Optional[str] = ..., scheme: _Optional[str] = ..., name: _Optional[str] = ..., reason: _Optional[_Union[NotCarriedReason, str]] = ...) -> None: ...

class StorageDeclaration(_message.Message):
    __slots__ = ("retention_days", "record_kinds")
    RETENTION_DAYS_FIELD_NUMBER: _ClassVar[int]
    RECORD_KINDS_FIELD_NUMBER: _ClassVar[int]
    retention_days: int
    record_kinds: _containers.RepeatedCompositeFieldContainer[RawRecordKind]
    def __init__(self, retention_days: _Optional[int] = ..., record_kinds: _Optional[_Iterable[_Union[RawRecordKind, _Mapping]]] = ...) -> None: ...

class RawRecordKind(_message.Message):
    __slots__ = ("name", "label", "window_days", "archivable")
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    WINDOW_DAYS_FIELD_NUMBER: _ClassVar[int]
    ARCHIVABLE_FIELD_NUMBER: _ClassVar[int]
    name: str
    label: str
    window_days: int
    archivable: bool
    def __init__(self, name: _Optional[str] = ..., label: _Optional[str] = ..., window_days: _Optional[int] = ..., archivable: bool = ...) -> None: ...

class InterfaceDeclaration(_message.Message):
    __slots__ = ("loopback_port", "title", "pages", "widgets", "sends_contexts", "hears_contexts")
    LOOPBACK_PORT_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    PAGES_FIELD_NUMBER: _ClassVar[int]
    WIDGETS_FIELD_NUMBER: _ClassVar[int]
    SENDS_CONTEXTS_FIELD_NUMBER: _ClassVar[int]
    HEARS_CONTEXTS_FIELD_NUMBER: _ClassVar[int]
    loopback_port: int
    title: str
    pages: _containers.RepeatedCompositeFieldContainer[PageDeclaration]
    widgets: _containers.RepeatedCompositeFieldContainer[WidgetDeclaration]
    sends_contexts: _containers.RepeatedScalarFieldContainer[str]
    hears_contexts: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, loopback_port: _Optional[int] = ..., title: _Optional[str] = ..., pages: _Optional[_Iterable[_Union[PageDeclaration, _Mapping]]] = ..., widgets: _Optional[_Iterable[_Union[WidgetDeclaration, _Mapping]]] = ..., sends_contexts: _Optional[_Iterable[str]] = ..., hears_contexts: _Optional[_Iterable[str]] = ...) -> None: ...

class WidgetDeclaration(_message.Message):
    __slots__ = ("name", "title", "path", "preferred_width", "preferred_height", "levels", "roles", "sends_contexts", "hears_contexts")
    NAME_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    PATH_FIELD_NUMBER: _ClassVar[int]
    PREFERRED_WIDTH_FIELD_NUMBER: _ClassVar[int]
    PREFERRED_HEIGHT_FIELD_NUMBER: _ClassVar[int]
    LEVELS_FIELD_NUMBER: _ClassVar[int]
    ROLES_FIELD_NUMBER: _ClassVar[int]
    SENDS_CONTEXTS_FIELD_NUMBER: _ClassVar[int]
    HEARS_CONTEXTS_FIELD_NUMBER: _ClassVar[int]
    name: str
    title: str
    path: str
    preferred_width: int
    preferred_height: int
    levels: _containers.RepeatedScalarFieldContainer[AccessLevel]
    roles: _containers.RepeatedScalarFieldContainer[str]
    sends_contexts: _containers.RepeatedScalarFieldContainer[str]
    hears_contexts: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, name: _Optional[str] = ..., title: _Optional[str] = ..., path: _Optional[str] = ..., preferred_width: _Optional[int] = ..., preferred_height: _Optional[int] = ..., levels: _Optional[_Iterable[_Union[AccessLevel, str]]] = ..., roles: _Optional[_Iterable[str]] = ..., sends_contexts: _Optional[_Iterable[str]] = ..., hears_contexts: _Optional[_Iterable[str]] = ...) -> None: ...

class PageDeclaration(_message.Message):
    __slots__ = ("path", "title", "levels", "roles")
    PATH_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    LEVELS_FIELD_NUMBER: _ClassVar[int]
    ROLES_FIELD_NUMBER: _ClassVar[int]
    path: str
    title: str
    levels: _containers.RepeatedScalarFieldContainer[AccessLevel]
    roles: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, path: _Optional[str] = ..., title: _Optional[str] = ..., levels: _Optional[_Iterable[_Union[AccessLevel, str]]] = ..., roles: _Optional[_Iterable[str]] = ...) -> None: ...

class SettingDeclaration(_message.Message):
    __slots__ = ("name", "type", "required", "secret", "description", "label", "default_value", "unit", "choices", "applies_when", "developer", "columns", "most_rows", "roles", "per_person")
    NAME_FIELD_NUMBER: _ClassVar[int]
    TYPE_FIELD_NUMBER: _ClassVar[int]
    REQUIRED_FIELD_NUMBER: _ClassVar[int]
    SECRET_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    DEFAULT_VALUE_FIELD_NUMBER: _ClassVar[int]
    UNIT_FIELD_NUMBER: _ClassVar[int]
    CHOICES_FIELD_NUMBER: _ClassVar[int]
    APPLIES_WHEN_FIELD_NUMBER: _ClassVar[int]
    DEVELOPER_FIELD_NUMBER: _ClassVar[int]
    COLUMNS_FIELD_NUMBER: _ClassVar[int]
    MOST_ROWS_FIELD_NUMBER: _ClassVar[int]
    ROLES_FIELD_NUMBER: _ClassVar[int]
    PER_PERSON_FIELD_NUMBER: _ClassVar[int]
    name: str
    type: SettingType
    required: bool
    secret: bool
    description: str
    label: str
    default_value: str
    unit: str
    choices: _containers.RepeatedCompositeFieldContainer[SettingChoice]
    applies_when: SettingCondition
    developer: bool
    columns: _containers.RepeatedCompositeFieldContainer[SettingColumn]
    most_rows: int
    roles: _containers.RepeatedScalarFieldContainer[str]
    per_person: bool
    def __init__(self, name: _Optional[str] = ..., type: _Optional[_Union[SettingType, str]] = ..., required: bool = ..., secret: bool = ..., description: _Optional[str] = ..., label: _Optional[str] = ..., default_value: _Optional[str] = ..., unit: _Optional[str] = ..., choices: _Optional[_Iterable[_Union[SettingChoice, _Mapping]]] = ..., applies_when: _Optional[_Union[SettingCondition, _Mapping]] = ..., developer: bool = ..., columns: _Optional[_Iterable[_Union[SettingColumn, _Mapping]]] = ..., most_rows: _Optional[int] = ..., roles: _Optional[_Iterable[str]] = ..., per_person: bool = ...) -> None: ...

class SettingColumn(_message.Message):
    __slots__ = ("name", "label", "type", "required", "description", "choices")
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    TYPE_FIELD_NUMBER: _ClassVar[int]
    REQUIRED_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    CHOICES_FIELD_NUMBER: _ClassVar[int]
    name: str
    label: str
    type: SettingColumnType
    required: bool
    description: str
    choices: _containers.RepeatedCompositeFieldContainer[SettingChoice]
    def __init__(self, name: _Optional[str] = ..., label: _Optional[str] = ..., type: _Optional[_Union[SettingColumnType, str]] = ..., required: bool = ..., description: _Optional[str] = ..., choices: _Optional[_Iterable[_Union[SettingChoice, _Mapping]]] = ...) -> None: ...

class SettingChoice(_message.Message):
    __slots__ = ("value", "label", "description")
    VALUE_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    value: str
    label: str
    description: str
    def __init__(self, value: _Optional[str] = ..., label: _Optional[str] = ..., description: _Optional[str] = ...) -> None: ...

class SettingCondition(_message.Message):
    __slots__ = ("setting", "one_of")
    SETTING_FIELD_NUMBER: _ClassVar[int]
    ONE_OF_FIELD_NUMBER: _ClassVar[int]
    setting: str
    one_of: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, setting: _Optional[str] = ..., one_of: _Optional[_Iterable[str]] = ...) -> None: ...

class RegisterReply(_message.Message):
    __slots__ = ("admitted", "deployment_id", "refusal_reason", "publish_grants", "subscribe_grants", "instance_id", "roles", "shard", "shards")
    ADMITTED_FIELD_NUMBER: _ClassVar[int]
    DEPLOYMENT_ID_FIELD_NUMBER: _ClassVar[int]
    REFUSAL_REASON_FIELD_NUMBER: _ClassVar[int]
    PUBLISH_GRANTS_FIELD_NUMBER: _ClassVar[int]
    SUBSCRIBE_GRANTS_FIELD_NUMBER: _ClassVar[int]
    INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    ROLES_FIELD_NUMBER: _ClassVar[int]
    SHARD_FIELD_NUMBER: _ClassVar[int]
    SHARDS_FIELD_NUMBER: _ClassVar[int]
    admitted: bool
    deployment_id: str
    refusal_reason: str
    publish_grants: _containers.RepeatedScalarFieldContainer[str]
    subscribe_grants: _containers.RepeatedScalarFieldContainer[str]
    instance_id: str
    roles: _containers.RepeatedScalarFieldContainer[str]
    shard: int
    shards: int
    def __init__(self, admitted: bool = ..., deployment_id: _Optional[str] = ..., refusal_reason: _Optional[str] = ..., publish_grants: _Optional[_Iterable[str]] = ..., subscribe_grants: _Optional[_Iterable[str]] = ..., instance_id: _Optional[str] = ..., roles: _Optional[_Iterable[str]] = ..., shard: _Optional[int] = ..., shards: _Optional[int] = ...) -> None: ...

class HeartbeatRequest(_message.Message):
    __slots__ = ("healthy", "detail", "figures", "not_carried_seen", "stored", "model_tokens")
    HEALTHY_FIELD_NUMBER: _ClassVar[int]
    DETAIL_FIELD_NUMBER: _ClassVar[int]
    FIGURES_FIELD_NUMBER: _ClassVar[int]
    NOT_CARRIED_SEEN_FIELD_NUMBER: _ClassVar[int]
    STORED_FIELD_NUMBER: _ClassVar[int]
    MODEL_TOKENS_FIELD_NUMBER: _ClassVar[int]
    healthy: bool
    detail: str
    figures: _containers.RepeatedCompositeFieldContainer[PluginFigure]
    not_carried_seen: _containers.RepeatedCompositeFieldContainer[NotCarriedSeen]
    stored: _containers.RepeatedCompositeFieldContainer[StoredSpan]
    model_tokens: _containers.RepeatedCompositeFieldContainer[ModelTokenCount]
    def __init__(self, healthy: bool = ..., detail: _Optional[str] = ..., figures: _Optional[_Iterable[_Union[PluginFigure, _Mapping]]] = ..., not_carried_seen: _Optional[_Iterable[_Union[NotCarriedSeen, _Mapping]]] = ..., stored: _Optional[_Iterable[_Union[StoredSpan, _Mapping]]] = ..., model_tokens: _Optional[_Iterable[_Union[ModelTokenCount, _Mapping]]] = ...) -> None: ...

class ModelTokenCount(_message.Message):
    __slots__ = ("endpoint", "subject", "client_name", "input_tokens", "output_tokens")
    ENDPOINT_FIELD_NUMBER: _ClassVar[int]
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    CLIENT_NAME_FIELD_NUMBER: _ClassVar[int]
    INPUT_TOKENS_FIELD_NUMBER: _ClassVar[int]
    OUTPUT_TOKENS_FIELD_NUMBER: _ClassVar[int]
    endpoint: str
    subject: str
    client_name: str
    input_tokens: int
    output_tokens: int
    def __init__(self, endpoint: _Optional[str] = ..., subject: _Optional[str] = ..., client_name: _Optional[str] = ..., input_tokens: _Optional[int] = ..., output_tokens: _Optional[int] = ...) -> None: ...

class StoredSpan(_message.Message):
    __slots__ = ("record_kind", "record_count", "first_received_ns", "last_received_ns", "bytes")
    RECORD_KIND_FIELD_NUMBER: _ClassVar[int]
    RECORD_COUNT_FIELD_NUMBER: _ClassVar[int]
    FIRST_RECEIVED_NS_FIELD_NUMBER: _ClassVar[int]
    LAST_RECEIVED_NS_FIELD_NUMBER: _ClassVar[int]
    BYTES_FIELD_NUMBER: _ClassVar[int]
    record_kind: str
    record_count: int
    first_received_ns: int
    last_received_ns: int
    bytes: int
    def __init__(self, record_kind: _Optional[str] = ..., record_count: _Optional[int] = ..., first_received_ns: _Optional[int] = ..., last_received_ns: _Optional[int] = ..., bytes: _Optional[int] = ...) -> None: ...

class NotCarriedSeen(_message.Message):
    __slots__ = ("scheme", "name", "count")
    SCHEME_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    COUNT_FIELD_NUMBER: _ClassVar[int]
    scheme: str
    name: str
    count: int
    def __init__(self, scheme: _Optional[str] = ..., name: _Optional[str] = ..., count: _Optional[int] = ...) -> None: ...

class PluginFigure(_message.Message):
    __slots__ = ("label", "count", "decimal", "text", "at_ns", "as_of_ns", "state", "why")
    LABEL_FIELD_NUMBER: _ClassVar[int]
    COUNT_FIELD_NUMBER: _ClassVar[int]
    DECIMAL_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    AT_NS_FIELD_NUMBER: _ClassVar[int]
    AS_OF_NS_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    label: str
    count: int
    decimal: Decimal
    text: str
    at_ns: int
    as_of_ns: int
    state: FigureState
    why: str
    def __init__(self, label: _Optional[str] = ..., count: _Optional[int] = ..., decimal: _Optional[_Union[Decimal, _Mapping]] = ..., text: _Optional[str] = ..., at_ns: _Optional[int] = ..., as_of_ns: _Optional[int] = ..., state: _Optional[_Union[FigureState, str]] = ..., why: _Optional[str] = ...) -> None: ...

class Decimal(_message.Message):
    __slots__ = ("high", "low", "scale")
    HIGH_FIELD_NUMBER: _ClassVar[int]
    LOW_FIELD_NUMBER: _ClassVar[int]
    SCALE_FIELD_NUMBER: _ClassVar[int]
    high: int
    low: int
    scale: int
    def __init__(self, high: _Optional[int] = ..., low: _Optional[int] = ..., scale: _Optional[int] = ...) -> None: ...

class AsReported(_message.Message):
    __slots__ = ("scheme", "code", "text")
    SCHEME_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    scheme: str
    code: str
    text: str
    def __init__(self, scheme: _Optional[str] = ..., code: _Optional[str] = ..., text: _Optional[str] = ...) -> None: ...

class RawRecordRef(_message.Message):
    __slots__ = ("instance_id", "key")
    INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    instance_id: str
    key: str
    def __init__(self, instance_id: _Optional[str] = ..., key: _Optional[str] = ...) -> None: ...

class Provenance(_message.Message):
    __slots__ = ("field", "kind", "raw_record", "source", "person", "rule", "date_basis")
    FIELD_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    RAW_RECORD_FIELD_NUMBER: _ClassVar[int]
    SOURCE_FIELD_NUMBER: _ClassVar[int]
    PERSON_FIELD_NUMBER: _ClassVar[int]
    RULE_FIELD_NUMBER: _ClassVar[int]
    DATE_BASIS_FIELD_NUMBER: _ClassVar[int]
    field: str
    kind: ProvenanceKind
    raw_record: RawRecordRef
    source: str
    person: str
    rule: str
    date_basis: DateBasis
    def __init__(self, field: _Optional[str] = ..., kind: _Optional[_Union[ProvenanceKind, str]] = ..., raw_record: _Optional[_Union[RawRecordRef, _Mapping]] = ..., source: _Optional[str] = ..., person: _Optional[str] = ..., rule: _Optional[str] = ..., date_basis: _Optional[_Union[DateBasis, _Mapping]] = ...) -> None: ...

class DateBasis(_message.Message):
    __slots__ = ("rule", "calendars")
    RULE_FIELD_NUMBER: _ClassVar[int]
    CALENDARS_FIELD_NUMBER: _ClassVar[int]
    rule: DateRuleRef
    calendars: _containers.RepeatedCompositeFieldContainer[CalendarRef]
    def __init__(self, rule: _Optional[_Union[DateRuleRef, _Mapping]] = ..., calendars: _Optional[_Iterable[_Union[CalendarRef, _Mapping]]] = ...) -> None: ...

class DateRuleRef(_message.Message):
    __slots__ = ("kind", "subject", "version")
    KIND_FIELD_NUMBER: _ClassVar[int]
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    kind: DateRuleKind
    subject: str
    version: int
    def __init__(self, kind: _Optional[_Union[DateRuleKind, str]] = ..., subject: _Optional[str] = ..., version: _Optional[int] = ...) -> None: ...

class CalendarRef(_message.Message):
    __slots__ = ("calendar_id", "version")
    CALENDAR_ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    calendar_id: str
    version: int
    def __init__(self, calendar_id: _Optional[str] = ..., version: _Optional[int] = ...) -> None: ...

class Backfill(_message.Message):
    __slots__ = ("contract_version", "field")
    CONTRACT_VERSION_FIELD_NUMBER: _ClassVar[int]
    FIELD_FIELD_NUMBER: _ClassVar[int]
    contract_version: str
    field: str
    def __init__(self, contract_version: _Optional[str] = ..., field: _Optional[str] = ...) -> None: ...

class HeartbeatReply(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class LeaveRequest(_message.Message):
    __slots__ = ("reason",)
    REASON_FIELD_NUMBER: _ClassVar[int]
    reason: str
    def __init__(self, reason: _Optional[str] = ...) -> None: ...

class LeaveReply(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class WatchSettingsRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class SettingsDelivery(_message.Message):
    __slots__ = ("values", "missing_required")
    VALUES_FIELD_NUMBER: _ClassVar[int]
    MISSING_REQUIRED_FIELD_NUMBER: _ClassVar[int]
    values: _containers.RepeatedCompositeFieldContainer[SettingValue]
    missing_required: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, values: _Optional[_Iterable[_Union[SettingValue, _Mapping]]] = ..., missing_required: _Optional[_Iterable[str]] = ...) -> None: ...

class SettingValue(_message.Message):
    __slots__ = ("name", "value")
    NAME_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    name: str
    value: str
    def __init__(self, name: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...

class CallerAssertion(_message.Message):
    __slots__ = ("claims", "signature", "key_id")
    CLAIMS_FIELD_NUMBER: _ClassVar[int]
    SIGNATURE_FIELD_NUMBER: _ClassVar[int]
    KEY_ID_FIELD_NUMBER: _ClassVar[int]
    claims: bytes
    signature: bytes
    key_id: str
    def __init__(self, claims: _Optional[bytes] = ..., signature: _Optional[bytes] = ..., key_id: _Optional[str] = ...) -> None: ...

class CallerClaims(_message.Message):
    __slots__ = ("subject", "display_name", "audience_instance_id", "level", "read_account_ids", "write_account_ids", "issued_at_ns", "expires_at_ns", "assertion_id", "deployment_admin", "delegation_id", "client_name", "tool_name", "roles", "prepared_call_id", "own_settings", "second_pair_of_eyes", "subject_kind", "owner_subject", "algorithm_id", "connectivity_instance_ids", "demo_connectivity_instance_ids", "statement_kind")
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_NAME_FIELD_NUMBER: _ClassVar[int]
    AUDIENCE_INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    LEVEL_FIELD_NUMBER: _ClassVar[int]
    READ_ACCOUNT_IDS_FIELD_NUMBER: _ClassVar[int]
    WRITE_ACCOUNT_IDS_FIELD_NUMBER: _ClassVar[int]
    ISSUED_AT_NS_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_NS_FIELD_NUMBER: _ClassVar[int]
    ASSERTION_ID_FIELD_NUMBER: _ClassVar[int]
    DEPLOYMENT_ADMIN_FIELD_NUMBER: _ClassVar[int]
    DELEGATION_ID_FIELD_NUMBER: _ClassVar[int]
    CLIENT_NAME_FIELD_NUMBER: _ClassVar[int]
    TOOL_NAME_FIELD_NUMBER: _ClassVar[int]
    ROLES_FIELD_NUMBER: _ClassVar[int]
    PREPARED_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    OWN_SETTINGS_FIELD_NUMBER: _ClassVar[int]
    SECOND_PAIR_OF_EYES_FIELD_NUMBER: _ClassVar[int]
    SUBJECT_KIND_FIELD_NUMBER: _ClassVar[int]
    OWNER_SUBJECT_FIELD_NUMBER: _ClassVar[int]
    ALGORITHM_ID_FIELD_NUMBER: _ClassVar[int]
    CONNECTIVITY_INSTANCE_IDS_FIELD_NUMBER: _ClassVar[int]
    DEMO_CONNECTIVITY_INSTANCE_IDS_FIELD_NUMBER: _ClassVar[int]
    STATEMENT_KIND_FIELD_NUMBER: _ClassVar[int]
    subject: str
    display_name: str
    audience_instance_id: str
    level: AccessLevel
    read_account_ids: _containers.RepeatedScalarFieldContainer[str]
    write_account_ids: _containers.RepeatedScalarFieldContainer[str]
    issued_at_ns: int
    expires_at_ns: int
    assertion_id: str
    deployment_admin: bool
    delegation_id: str
    client_name: str
    tool_name: str
    roles: _containers.RepeatedCompositeFieldContainer[RoleAccess]
    prepared_call_id: str
    own_settings: _containers.RepeatedCompositeFieldContainer[SettingValue]
    second_pair_of_eyes: _containers.RepeatedScalarFieldContainer[str]
    subject_kind: _envelope_pb2.SubjectKind
    owner_subject: str
    algorithm_id: str
    connectivity_instance_ids: _containers.RepeatedScalarFieldContainer[str]
    demo_connectivity_instance_ids: _containers.RepeatedScalarFieldContainer[str]
    statement_kind: StatementKind
    def __init__(self, subject: _Optional[str] = ..., display_name: _Optional[str] = ..., audience_instance_id: _Optional[str] = ..., level: _Optional[_Union[AccessLevel, str]] = ..., read_account_ids: _Optional[_Iterable[str]] = ..., write_account_ids: _Optional[_Iterable[str]] = ..., issued_at_ns: _Optional[int] = ..., expires_at_ns: _Optional[int] = ..., assertion_id: _Optional[str] = ..., deployment_admin: bool = ..., delegation_id: _Optional[str] = ..., client_name: _Optional[str] = ..., tool_name: _Optional[str] = ..., roles: _Optional[_Iterable[_Union[RoleAccess, _Mapping]]] = ..., prepared_call_id: _Optional[str] = ..., own_settings: _Optional[_Iterable[_Union[SettingValue, _Mapping]]] = ..., second_pair_of_eyes: _Optional[_Iterable[str]] = ..., subject_kind: _Optional[_Union[_envelope_pb2.SubjectKind, str]] = ..., owner_subject: _Optional[str] = ..., algorithm_id: _Optional[str] = ..., connectivity_instance_ids: _Optional[_Iterable[str]] = ..., demo_connectivity_instance_ids: _Optional[_Iterable[str]] = ..., statement_kind: _Optional[_Union[StatementKind, str]] = ...) -> None: ...

class ActClaims(_message.Message):
    __slots__ = ("statement_kind", "subject", "subject_kind", "owner_subject", "algorithm_id", "delegation_id", "client_name", "prepared_call_id", "second_pair", "preparer_subject", "preparer_subject_kind", "audience_instance_id", "level", "operations", "account_ids", "record_ids", "connectivity_instance_ids", "demo_connectivity_instance_ids", "issued_at_ns", "expires_at_ns", "assertion_id")
    STATEMENT_KIND_FIELD_NUMBER: _ClassVar[int]
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    SUBJECT_KIND_FIELD_NUMBER: _ClassVar[int]
    OWNER_SUBJECT_FIELD_NUMBER: _ClassVar[int]
    ALGORITHM_ID_FIELD_NUMBER: _ClassVar[int]
    DELEGATION_ID_FIELD_NUMBER: _ClassVar[int]
    CLIENT_NAME_FIELD_NUMBER: _ClassVar[int]
    PREPARED_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    SECOND_PAIR_FIELD_NUMBER: _ClassVar[int]
    PREPARER_SUBJECT_FIELD_NUMBER: _ClassVar[int]
    PREPARER_SUBJECT_KIND_FIELD_NUMBER: _ClassVar[int]
    AUDIENCE_INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    LEVEL_FIELD_NUMBER: _ClassVar[int]
    OPERATIONS_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_IDS_FIELD_NUMBER: _ClassVar[int]
    RECORD_IDS_FIELD_NUMBER: _ClassVar[int]
    CONNECTIVITY_INSTANCE_IDS_FIELD_NUMBER: _ClassVar[int]
    DEMO_CONNECTIVITY_INSTANCE_IDS_FIELD_NUMBER: _ClassVar[int]
    ISSUED_AT_NS_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_NS_FIELD_NUMBER: _ClassVar[int]
    ASSERTION_ID_FIELD_NUMBER: _ClassVar[int]
    statement_kind: StatementKind
    subject: str
    subject_kind: _envelope_pb2.SubjectKind
    owner_subject: str
    algorithm_id: str
    delegation_id: str
    client_name: str
    prepared_call_id: str
    second_pair: bool
    preparer_subject: str
    preparer_subject_kind: _envelope_pb2.SubjectKind
    audience_instance_id: str
    level: AccessLevel
    operations: _containers.RepeatedScalarFieldContainer[str]
    account_ids: _containers.RepeatedScalarFieldContainer[str]
    record_ids: _containers.RepeatedScalarFieldContainer[str]
    connectivity_instance_ids: _containers.RepeatedScalarFieldContainer[str]
    demo_connectivity_instance_ids: _containers.RepeatedScalarFieldContainer[str]
    issued_at_ns: int
    expires_at_ns: int
    assertion_id: str
    def __init__(self, statement_kind: _Optional[_Union[StatementKind, str]] = ..., subject: _Optional[str] = ..., subject_kind: _Optional[_Union[_envelope_pb2.SubjectKind, str]] = ..., owner_subject: _Optional[str] = ..., algorithm_id: _Optional[str] = ..., delegation_id: _Optional[str] = ..., client_name: _Optional[str] = ..., prepared_call_id: _Optional[str] = ..., second_pair: bool = ..., preparer_subject: _Optional[str] = ..., preparer_subject_kind: _Optional[_Union[_envelope_pb2.SubjectKind, str]] = ..., audience_instance_id: _Optional[str] = ..., level: _Optional[_Union[AccessLevel, str]] = ..., operations: _Optional[_Iterable[str]] = ..., account_ids: _Optional[_Iterable[str]] = ..., record_ids: _Optional[_Iterable[str]] = ..., connectivity_instance_ids: _Optional[_Iterable[str]] = ..., demo_connectivity_instance_ids: _Optional[_Iterable[str]] = ..., issued_at_ns: _Optional[int] = ..., expires_at_ns: _Optional[int] = ..., assertion_id: _Optional[str] = ...) -> None: ...

class ScopeStatement(_message.Message):
    __slots__ = ("statement_kind", "audience_instance_id", "read_scope_digest", "write_scope_digest", "scope_position", "issued_at_ns", "expires_at_ns")
    STATEMENT_KIND_FIELD_NUMBER: _ClassVar[int]
    AUDIENCE_INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    READ_SCOPE_DIGEST_FIELD_NUMBER: _ClassVar[int]
    WRITE_SCOPE_DIGEST_FIELD_NUMBER: _ClassVar[int]
    SCOPE_POSITION_FIELD_NUMBER: _ClassVar[int]
    ISSUED_AT_NS_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_NS_FIELD_NUMBER: _ClassVar[int]
    statement_kind: StatementKind
    audience_instance_id: str
    read_scope_digest: bytes
    write_scope_digest: bytes
    scope_position: int
    issued_at_ns: int
    expires_at_ns: int
    def __init__(self, statement_kind: _Optional[_Union[StatementKind, str]] = ..., audience_instance_id: _Optional[str] = ..., read_scope_digest: _Optional[bytes] = ..., write_scope_digest: _Optional[bytes] = ..., scope_position: _Optional[int] = ..., issued_at_ns: _Optional[int] = ..., expires_at_ns: _Optional[int] = ...) -> None: ...

class RoleAccess(_message.Message):
    __slots__ = ("role", "level", "read_positions", "write_positions")
    ROLE_FIELD_NUMBER: _ClassVar[int]
    LEVEL_FIELD_NUMBER: _ClassVar[int]
    READ_POSITIONS_FIELD_NUMBER: _ClassVar[int]
    WRITE_POSITIONS_FIELD_NUMBER: _ClassVar[int]
    role: str
    level: AccessLevel
    read_positions: _containers.RepeatedScalarFieldContainer[int]
    write_positions: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, role: _Optional[str] = ..., level: _Optional[_Union[AccessLevel, str]] = ..., read_positions: _Optional[_Iterable[int]] = ..., write_positions: _Optional[_Iterable[int]] = ...) -> None: ...

class ReadPluginAccessRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ReadPluginAccessReply(_message.Message):
    __slots__ = ("user_groups", "people")
    USER_GROUPS_FIELD_NUMBER: _ClassVar[int]
    PEOPLE_FIELD_NUMBER: _ClassVar[int]
    user_groups: _containers.RepeatedCompositeFieldContainer[UserGroupAccess]
    people: _containers.RepeatedCompositeFieldContainer[PersonAccess]
    def __init__(self, user_groups: _Optional[_Iterable[_Union[UserGroupAccess, _Mapping]]] = ..., people: _Optional[_Iterable[_Union[PersonAccess, _Mapping]]] = ...) -> None: ...

class UserGroupAccess(_message.Message):
    __slots__ = ("user_group_id", "name", "read_account_ids", "write_account_ids", "roles")
    USER_GROUP_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    READ_ACCOUNT_IDS_FIELD_NUMBER: _ClassVar[int]
    WRITE_ACCOUNT_IDS_FIELD_NUMBER: _ClassVar[int]
    ROLES_FIELD_NUMBER: _ClassVar[int]
    user_group_id: str
    name: str
    read_account_ids: _containers.RepeatedScalarFieldContainer[str]
    write_account_ids: _containers.RepeatedScalarFieldContainer[str]
    roles: _containers.RepeatedCompositeFieldContainer[RoleAccess]
    def __init__(self, user_group_id: _Optional[str] = ..., name: _Optional[str] = ..., read_account_ids: _Optional[_Iterable[str]] = ..., write_account_ids: _Optional[_Iterable[str]] = ..., roles: _Optional[_Iterable[_Union[RoleAccess, _Mapping]]] = ...) -> None: ...

class PersonAccess(_message.Message):
    __slots__ = ("subject", "display_name", "user_group_ids", "last_signed_in_at_ns", "read_account_ids", "write_account_ids", "roles")
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_NAME_FIELD_NUMBER: _ClassVar[int]
    USER_GROUP_IDS_FIELD_NUMBER: _ClassVar[int]
    LAST_SIGNED_IN_AT_NS_FIELD_NUMBER: _ClassVar[int]
    READ_ACCOUNT_IDS_FIELD_NUMBER: _ClassVar[int]
    WRITE_ACCOUNT_IDS_FIELD_NUMBER: _ClassVar[int]
    ROLES_FIELD_NUMBER: _ClassVar[int]
    subject: str
    display_name: str
    user_group_ids: _containers.RepeatedScalarFieldContainer[str]
    last_signed_in_at_ns: int
    read_account_ids: _containers.RepeatedScalarFieldContainer[str]
    write_account_ids: _containers.RepeatedScalarFieldContainer[str]
    roles: _containers.RepeatedCompositeFieldContainer[RoleAccess]
    def __init__(self, subject: _Optional[str] = ..., display_name: _Optional[str] = ..., user_group_ids: _Optional[_Iterable[str]] = ..., last_signed_in_at_ns: _Optional[int] = ..., read_account_ids: _Optional[_Iterable[str]] = ..., write_account_ids: _Optional[_Iterable[str]] = ..., roles: _Optional[_Iterable[_Union[RoleAccess, _Mapping]]] = ...) -> None: ...

class WatchAccountScopeRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class AccountScopeDelivery(_message.Message):
    __slots__ = ("read_account_ids", "write_account_ids", "links", "connectivity_link", "connectivity_links", "venue_account_map")
    READ_ACCOUNT_IDS_FIELD_NUMBER: _ClassVar[int]
    WRITE_ACCOUNT_IDS_FIELD_NUMBER: _ClassVar[int]
    LINKS_FIELD_NUMBER: _ClassVar[int]
    CONNECTIVITY_LINK_FIELD_NUMBER: _ClassVar[int]
    CONNECTIVITY_LINKS_FIELD_NUMBER: _ClassVar[int]
    VENUE_ACCOUNT_MAP_FIELD_NUMBER: _ClassVar[int]
    read_account_ids: _containers.RepeatedScalarFieldContainer[str]
    write_account_ids: _containers.RepeatedScalarFieldContainer[str]
    links: _containers.RepeatedCompositeFieldContainer[LinkedExternalAccount]
    connectivity_link: ConnectivityLink
    connectivity_links: _containers.RepeatedCompositeFieldContainer[ConnectivityLink]
    venue_account_map: VenueAccountMap
    def __init__(self, read_account_ids: _Optional[_Iterable[str]] = ..., write_account_ids: _Optional[_Iterable[str]] = ..., links: _Optional[_Iterable[_Union[LinkedExternalAccount, _Mapping]]] = ..., connectivity_link: _Optional[_Union[ConnectivityLink, _Mapping]] = ..., connectivity_links: _Optional[_Iterable[_Union[ConnectivityLink, _Mapping]]] = ..., venue_account_map: _Optional[_Union[VenueAccountMap, _Mapping]] = ...) -> None: ...

class ConnectivityLink(_message.Message):
    __slots__ = ("connectivity_instance_id", "available", "ems_instance_id", "users")
    CONNECTIVITY_INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    AVAILABLE_FIELD_NUMBER: _ClassVar[int]
    EMS_INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    USERS_FIELD_NUMBER: _ClassVar[int]
    connectivity_instance_id: str
    available: bool
    ems_instance_id: str
    users: _containers.RepeatedCompositeFieldContainer[ConnectivityUser]
    def __init__(self, connectivity_instance_id: _Optional[str] = ..., available: bool = ..., ems_instance_id: _Optional[str] = ..., users: _Optional[_Iterable[_Union[ConnectivityUser, _Mapping]]] = ...) -> None: ...

class ConnectivityUser(_message.Message):
    __slots__ = ("subject", "service_account_id", "user_group_id")
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    SERVICE_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    USER_GROUP_ID_FIELD_NUMBER: _ClassVar[int]
    subject: str
    service_account_id: str
    user_group_id: str
    def __init__(self, subject: _Optional[str] = ..., service_account_id: _Optional[str] = ..., user_group_id: _Optional[str] = ...) -> None: ...

class VenueAccountMap(_message.Message):
    __slots__ = ("ems_instance_id", "mappings")
    EMS_INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    MAPPINGS_FIELD_NUMBER: _ClassVar[int]
    ems_instance_id: str
    mappings: _containers.RepeatedCompositeFieldContainer[VenueAccountMapping]
    def __init__(self, ems_instance_id: _Optional[str] = ..., mappings: _Optional[_Iterable[_Union[VenueAccountMapping, _Mapping]]] = ...) -> None: ...

class VenueAccountMapping(_message.Message):
    __slots__ = ("connectivity_instance_id", "venue_account_code", "account_id")
    CONNECTIVITY_INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    VENUE_ACCOUNT_CODE_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    connectivity_instance_id: str
    venue_account_code: str
    account_id: str
    def __init__(self, connectivity_instance_id: _Optional[str] = ..., venue_account_code: _Optional[str] = ..., account_id: _Optional[str] = ...) -> None: ...

class LinkedExternalAccount(_message.Message):
    __slots__ = ("external_account_id", "account_id", "account_name")
    EXTERNAL_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_NAME_FIELD_NUMBER: _ClassVar[int]
    external_account_id: str
    account_id: str
    account_name: str
    def __init__(self, external_account_id: _Optional[str] = ..., account_id: _Optional[str] = ..., account_name: _Optional[str] = ...) -> None: ...

class RecordMoveRequest(_message.Message):
    __slots__ = ("record_kind", "unit", "record_count", "first_received_ns", "last_received_ns", "outcome", "rule")
    RECORD_KIND_FIELD_NUMBER: _ClassVar[int]
    UNIT_FIELD_NUMBER: _ClassVar[int]
    RECORD_COUNT_FIELD_NUMBER: _ClassVar[int]
    FIRST_RECEIVED_NS_FIELD_NUMBER: _ClassVar[int]
    LAST_RECEIVED_NS_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    RULE_FIELD_NUMBER: _ClassVar[int]
    record_kind: str
    unit: str
    record_count: int
    first_received_ns: int
    last_received_ns: int
    outcome: MoveOutcome
    rule: str
    def __init__(self, record_kind: _Optional[str] = ..., unit: _Optional[str] = ..., record_count: _Optional[int] = ..., first_received_ns: _Optional[int] = ..., last_received_ns: _Optional[int] = ..., outcome: _Optional[_Union[MoveOutcome, str]] = ..., rule: _Optional[str] = ...) -> None: ...

class RecordMoveReply(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class FileTicketRequest(_message.Message):
    __slots__ = ("title", "seen", "kind", "concerns", "step", "operation", "reason", "paths", "references", "idempotency_key")
    TITLE_FIELD_NUMBER: _ClassVar[int]
    SEEN_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    CONCERNS_FIELD_NUMBER: _ClassVar[int]
    STEP_FIELD_NUMBER: _ClassVar[int]
    OPERATION_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    PATHS_FIELD_NUMBER: _ClassVar[int]
    REFERENCES_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    title: str
    seen: str
    kind: TicketKind
    concerns: TicketSubject
    step: str
    operation: str
    reason: str
    paths: _containers.RepeatedScalarFieldContainer[str]
    references: _containers.RepeatedCompositeFieldContainer[TicketReference]
    idempotency_key: str
    def __init__(self, title: _Optional[str] = ..., seen: _Optional[str] = ..., kind: _Optional[_Union[TicketKind, str]] = ..., concerns: _Optional[_Union[TicketSubject, _Mapping]] = ..., step: _Optional[str] = ..., operation: _Optional[str] = ..., reason: _Optional[str] = ..., paths: _Optional[_Iterable[str]] = ..., references: _Optional[_Iterable[_Union[TicketReference, _Mapping]]] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class TicketSubject(_message.Message):
    __slots__ = ("kind", "instance_id", "version")
    KIND_FIELD_NUMBER: _ClassVar[int]
    INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    kind: str
    instance_id: str
    version: str
    def __init__(self, kind: _Optional[str] = ..., instance_id: _Optional[str] = ..., version: _Optional[str] = ...) -> None: ...

class TicketReference(_message.Message):
    __slots__ = ("kind", "value", "account_id")
    KIND_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    kind: str
    value: str
    account_id: str
    def __init__(self, kind: _Optional[str] = ..., value: _Optional[str] = ..., account_id: _Optional[str] = ...) -> None: ...

class FileTicketReply(_message.Message):
    __slots__ = ("ticket_id", "outcome", "seen_count")
    TICKET_ID_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    SEEN_COUNT_FIELD_NUMBER: _ClassVar[int]
    ticket_id: str
    outcome: str
    seen_count: int
    def __init__(self, ticket_id: _Optional[str] = ..., outcome: _Optional[str] = ..., seen_count: _Optional[int] = ...) -> None: ...

class ListFiledTicketsRequest(_message.Message):
    __slots__ = ("ticket_ids", "idempotency_keys", "cursor")
    TICKET_IDS_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEYS_FIELD_NUMBER: _ClassVar[int]
    CURSOR_FIELD_NUMBER: _ClassVar[int]
    ticket_ids: _containers.RepeatedScalarFieldContainer[str]
    idempotency_keys: _containers.RepeatedScalarFieldContainer[str]
    cursor: str
    def __init__(self, ticket_ids: _Optional[_Iterable[str]] = ..., idempotency_keys: _Optional[_Iterable[str]] = ..., cursor: _Optional[str] = ...) -> None: ...

class ListFiledTicketsReply(_message.Message):
    __slots__ = ("tickets", "next_cursor")
    TICKETS_FIELD_NUMBER: _ClassVar[int]
    NEXT_CURSOR_FIELD_NUMBER: _ClassVar[int]
    tickets: _containers.RepeatedCompositeFieldContainer[FiledTicket]
    next_cursor: str
    def __init__(self, tickets: _Optional[_Iterable[_Union[FiledTicket, _Mapping]]] = ..., next_cursor: _Optional[str] = ...) -> None: ...

class FiledTicket(_message.Message):
    __slots__ = ("ticket_id", "idempotency_key", "state", "resolution", "seen_count", "first_seen_ns", "last_seen_ns", "answers")
    TICKET_ID_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    RESOLUTION_FIELD_NUMBER: _ClassVar[int]
    SEEN_COUNT_FIELD_NUMBER: _ClassVar[int]
    FIRST_SEEN_NS_FIELD_NUMBER: _ClassVar[int]
    LAST_SEEN_NS_FIELD_NUMBER: _ClassVar[int]
    ANSWERS_FIELD_NUMBER: _ClassVar[int]
    ticket_id: str
    idempotency_key: str
    state: TicketState
    resolution: TicketResolution
    seen_count: int
    first_seen_ns: int
    last_seen_ns: int
    answers: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, ticket_id: _Optional[str] = ..., idempotency_key: _Optional[str] = ..., state: _Optional[_Union[TicketState, str]] = ..., resolution: _Optional[_Union[TicketResolution, str]] = ..., seen_count: _Optional[int] = ..., first_seen_ns: _Optional[int] = ..., last_seen_ns: _Optional[int] = ..., answers: _Optional[_Iterable[str]] = ...) -> None: ...

class Refusal(_message.Message):
    __slots__ = ("reason", "fields", "retry_after_seconds", "facts")
    REASON_FIELD_NUMBER: _ClassVar[int]
    FIELDS_FIELD_NUMBER: _ClassVar[int]
    RETRY_AFTER_SECONDS_FIELD_NUMBER: _ClassVar[int]
    FACTS_FIELD_NUMBER: _ClassVar[int]
    reason: RefusalReason
    fields: _containers.RepeatedScalarFieldContainer[str]
    retry_after_seconds: int
    facts: RefusalFacts
    def __init__(self, reason: _Optional[_Union[RefusalReason, str]] = ..., fields: _Optional[_Iterable[str]] = ..., retry_after_seconds: _Optional[int] = ..., facts: _Optional[_Union[RefusalFacts, _Mapping]] = ...) -> None: ...

class RefusalFacts(_message.Message):
    __slots__ = ("ownership", "out_of_sequence", "too_wide", "database", "outcome_not_known", "before_retention", "kept_state_changed", "idempotency_conflict", "trading_instruction", "send_unresolved", "restore_not_checked", "delegation_required", "deadline_passed")
    OWNERSHIP_FIELD_NUMBER: _ClassVar[int]
    OUT_OF_SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    TOO_WIDE_FIELD_NUMBER: _ClassVar[int]
    DATABASE_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_NOT_KNOWN_FIELD_NUMBER: _ClassVar[int]
    BEFORE_RETENTION_FIELD_NUMBER: _ClassVar[int]
    KEPT_STATE_CHANGED_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_CONFLICT_FIELD_NUMBER: _ClassVar[int]
    TRADING_INSTRUCTION_FIELD_NUMBER: _ClassVar[int]
    SEND_UNRESOLVED_FIELD_NUMBER: _ClassVar[int]
    RESTORE_NOT_CHECKED_FIELD_NUMBER: _ClassVar[int]
    DELEGATION_REQUIRED_FIELD_NUMBER: _ClassVar[int]
    DEADLINE_PASSED_FIELD_NUMBER: _ClassVar[int]
    ownership: OwnershipFacts
    out_of_sequence: OutOfSequenceFacts
    too_wide: TooWideFacts
    database: DatabaseFacts
    outcome_not_known: OutcomeNotKnownFacts
    before_retention: BeforeRetentionFacts
    kept_state_changed: KeptStateChangedFacts
    idempotency_conflict: IdempotencyConflictFacts
    trading_instruction: TradingInstructionFacts
    send_unresolved: SendUnresolvedFacts
    restore_not_checked: RestoreNotCheckedFacts
    delegation_required: DelegationRequiredFacts
    deadline_passed: DeadlinePassedFacts
    def __init__(self, ownership: _Optional[_Union[OwnershipFacts, _Mapping]] = ..., out_of_sequence: _Optional[_Union[OutOfSequenceFacts, _Mapping]] = ..., too_wide: _Optional[_Union[TooWideFacts, _Mapping]] = ..., database: _Optional[_Union[DatabaseFacts, _Mapping]] = ..., outcome_not_known: _Optional[_Union[OutcomeNotKnownFacts, _Mapping]] = ..., before_retention: _Optional[_Union[BeforeRetentionFacts, _Mapping]] = ..., kept_state_changed: _Optional[_Union[KeptStateChangedFacts, _Mapping]] = ..., idempotency_conflict: _Optional[_Union[IdempotencyConflictFacts, _Mapping]] = ..., trading_instruction: _Optional[_Union[TradingInstructionFacts, _Mapping]] = ..., send_unresolved: _Optional[_Union[SendUnresolvedFacts, _Mapping]] = ..., restore_not_checked: _Optional[_Union[RestoreNotCheckedFacts, _Mapping]] = ..., delegation_required: _Optional[_Union[DelegationRequiredFacts, _Mapping]] = ..., deadline_passed: _Optional[_Union[DeadlinePassedFacts, _Mapping]] = ...) -> None: ...

class OwnershipFacts(_message.Message):
    __slots__ = ("item", "held_generation", "held_epoch", "owner_segment", "owner_generation", "owner_epoch", "map_position", "shape_number")
    ITEM_FIELD_NUMBER: _ClassVar[int]
    HELD_GENERATION_FIELD_NUMBER: _ClassVar[int]
    HELD_EPOCH_FIELD_NUMBER: _ClassVar[int]
    OWNER_SEGMENT_FIELD_NUMBER: _ClassVar[int]
    OWNER_GENERATION_FIELD_NUMBER: _ClassVar[int]
    OWNER_EPOCH_FIELD_NUMBER: _ClassVar[int]
    MAP_POSITION_FIELD_NUMBER: _ClassVar[int]
    SHAPE_NUMBER_FIELD_NUMBER: _ClassVar[int]
    item: str
    held_generation: int
    held_epoch: int
    owner_segment: str
    owner_generation: int
    owner_epoch: int
    map_position: int
    shape_number: int
    def __init__(self, item: _Optional[str] = ..., held_generation: _Optional[int] = ..., held_epoch: _Optional[int] = ..., owner_segment: _Optional[str] = ..., owner_generation: _Optional[int] = ..., owner_epoch: _Optional[int] = ..., map_position: _Optional[int] = ..., shape_number: _Optional[int] = ...) -> None: ...

class OutOfSequenceFacts(_message.Message):
    __slots__ = ("expected_previous_sequence",)
    EXPECTED_PREVIOUS_SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    expected_previous_sequence: int
    def __init__(self, expected_previous_sequence: _Optional[int] = ...) -> None: ...

class TooWideFacts(_message.Message):
    __slots__ = ("asked", "budget", "rule")
    ASKED_FIELD_NUMBER: _ClassVar[int]
    BUDGET_FIELD_NUMBER: _ClassVar[int]
    RULE_FIELD_NUMBER: _ClassVar[int]
    asked: int
    budget: int
    rule: str
    def __init__(self, asked: _Optional[int] = ..., budget: _Optional[int] = ..., rule: _Optional[str] = ...) -> None: ...

class DatabaseFacts(_message.Message):
    __slots__ = ("database", "restore_checking")
    DATABASE_FIELD_NUMBER: _ClassVar[int]
    RESTORE_CHECKING_FIELD_NUMBER: _ClassVar[int]
    database: str
    restore_checking: bool
    def __init__(self, database: _Optional[str] = ..., restore_checking: bool = ...) -> None: ...

class OutcomeNotKnownFacts(_message.Message):
    __slots__ = ("item", "database")
    ITEM_FIELD_NUMBER: _ClassVar[int]
    DATABASE_FIELD_NUMBER: _ClassVar[int]
    item: str
    database: str
    def __init__(self, item: _Optional[str] = ..., database: _Optional[str] = ...) -> None: ...

class BeforeRetentionFacts(_message.Message):
    __slots__ = ("earliest_watermark",)
    EARLIEST_WATERMARK_FIELD_NUMBER: _ClassVar[int]
    earliest_watermark: _journal_pb2.Watermark
    def __init__(self, earliest_watermark: _Optional[_Union[_journal_pb2.Watermark, _Mapping]] = ...) -> None: ...

class KeptStateChangedFacts(_message.Message):
    __slots__ = ("version",)
    VERSION_FIELD_NUMBER: _ClassVar[int]
    version: int
    def __init__(self, version: _Optional[int] = ...) -> None: ...

class IdempotencyConflictFacts(_message.Message):
    __slots__ = ("request_differs", "actor_differs")
    REQUEST_DIFFERS_FIELD_NUMBER: _ClassVar[int]
    ACTOR_DIFFERS_FIELD_NUMBER: _ClassVar[int]
    request_differs: bool
    actor_differs: bool
    def __init__(self, request_differs: bool = ..., actor_differs: bool = ...) -> None: ...

class TradingInstructionFacts(_message.Message):
    __slots__ = ("value", "target", "entry", "setter_level", "restore_id")
    VALUE_FIELD_NUMBER: _ClassVar[int]
    TARGET_FIELD_NUMBER: _ClassVar[int]
    ENTRY_FIELD_NUMBER: _ClassVar[int]
    SETTER_LEVEL_FIELD_NUMBER: _ClassVar[int]
    RESTORE_ID_FIELD_NUMBER: _ClassVar[int]
    value: TradingInstructionValue
    target: TradingInstructionTarget
    entry: _journal_pb2.JournalRef
    setter_level: SetterLevel
    restore_id: str
    def __init__(self, value: _Optional[_Union[TradingInstructionValue, str]] = ..., target: _Optional[_Union[TradingInstructionTarget, _Mapping]] = ..., entry: _Optional[_Union[_journal_pb2.JournalRef, _Mapping]] = ..., setter_level: _Optional[_Union[SetterLevel, str]] = ..., restore_id: _Optional[str] = ...) -> None: ...

class SendUnresolvedFacts(_message.Message):
    __slots__ = ("generation", "epoch", "restore_id")
    GENERATION_FIELD_NUMBER: _ClassVar[int]
    EPOCH_FIELD_NUMBER: _ClassVar[int]
    RESTORE_ID_FIELD_NUMBER: _ClassVar[int]
    generation: int
    epoch: int
    restore_id: str
    def __init__(self, generation: _Optional[int] = ..., epoch: _Optional[int] = ..., restore_id: _Optional[str] = ...) -> None: ...

class RestoreNotCheckedFacts(_message.Message):
    __slots__ = ("not_checked_stores", "not_acknowledged_ids")
    NOT_CHECKED_STORES_FIELD_NUMBER: _ClassVar[int]
    NOT_ACKNOWLEDGED_IDS_FIELD_NUMBER: _ClassVar[int]
    not_checked_stores: _containers.RepeatedScalarFieldContainer[str]
    not_acknowledged_ids: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, not_checked_stores: _Optional[_Iterable[str]] = ..., not_acknowledged_ids: _Optional[_Iterable[str]] = ...) -> None: ...

class DelegationRequiredFacts(_message.Message):
    __slots__ = ("connect_url",)
    CONNECT_URL_FIELD_NUMBER: _ClassVar[int]
    connect_url: str
    def __init__(self, connect_url: _Optional[str] = ...) -> None: ...

class DeadlinePassedFacts(_message.Message):
    __slots__ = ("check",)
    CHECK_FIELD_NUMBER: _ClassVar[int]
    check: DeadlineCheck
    def __init__(self, check: _Optional[_Union[DeadlineCheck, str]] = ...) -> None: ...

class TradingInstructionTarget(_message.Message):
    __slots__ = ("all_accounts", "account_id", "instance_id", "subject", "service_account_id", "user_group_id")
    ALL_ACCOUNTS_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    SERVICE_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    USER_GROUP_ID_FIELD_NUMBER: _ClassVar[int]
    all_accounts: bool
    account_id: str
    instance_id: str
    subject: str
    service_account_id: str
    user_group_id: str
    def __init__(self, all_accounts: bool = ..., account_id: _Optional[str] = ..., instance_id: _Optional[str] = ..., subject: _Optional[str] = ..., service_account_id: _Optional[str] = ..., user_group_id: _Optional[str] = ...) -> None: ...

class ReadPreparedCallRequest(_message.Message):
    __slots__ = ("prepared_call_id",)
    PREPARED_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    prepared_call_id: str
    def __init__(self, prepared_call_id: _Optional[str] = ...) -> None: ...

class ReadPreparedCallReply(_message.Message):
    __slots__ = ("prepared_call",)
    PREPARED_CALL_FIELD_NUMBER: _ClassVar[int]
    prepared_call: PreparedCall
    def __init__(self, prepared_call: _Optional[_Union[PreparedCall, _Mapping]] = ...) -> None: ...

class PreparedCall(_message.Message):
    __slots__ = ("prepared_call_id", "tool_name", "arguments_json", "prepared_by_subject", "prepared_by_display_name", "prepared_through_client", "reason", "state", "prepared_at_ns")
    PREPARED_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    TOOL_NAME_FIELD_NUMBER: _ClassVar[int]
    ARGUMENTS_JSON_FIELD_NUMBER: _ClassVar[int]
    PREPARED_BY_SUBJECT_FIELD_NUMBER: _ClassVar[int]
    PREPARED_BY_DISPLAY_NAME_FIELD_NUMBER: _ClassVar[int]
    PREPARED_THROUGH_CLIENT_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    PREPARED_AT_NS_FIELD_NUMBER: _ClassVar[int]
    prepared_call_id: str
    tool_name: str
    arguments_json: str
    prepared_by_subject: str
    prepared_by_display_name: str
    prepared_through_client: str
    reason: str
    state: PreparedCallState
    prepared_at_ns: int
    def __init__(self, prepared_call_id: _Optional[str] = ..., tool_name: _Optional[str] = ..., arguments_json: _Optional[str] = ..., prepared_by_subject: _Optional[str] = ..., prepared_by_display_name: _Optional[str] = ..., prepared_through_client: _Optional[str] = ..., reason: _Optional[str] = ..., state: _Optional[_Union[PreparedCallState, str]] = ..., prepared_at_ns: _Optional[int] = ...) -> None: ...

class SetOwnSettingsRequest(_message.Message):
    __slots__ = ("values",)
    VALUES_FIELD_NUMBER: _ClassVar[int]
    values: _containers.RepeatedCompositeFieldContainer[SettingValue]
    def __init__(self, values: _Optional[_Iterable[_Union[SettingValue, _Mapping]]] = ...) -> None: ...

class SetOwnSettingsReply(_message.Message):
    __slots__ = ("values",)
    VALUES_FIELD_NUMBER: _ClassVar[int]
    values: _containers.RepeatedCompositeFieldContainer[SettingValue]
    def __init__(self, values: _Optional[_Iterable[_Union[SettingValue, _Mapping]]] = ...) -> None: ...

class CallAsServiceAccountRequest(_message.Message):
    __slots__ = ("role", "tool_name", "arguments_json", "reason", "algorithm_id")
    ROLE_FIELD_NUMBER: _ClassVar[int]
    TOOL_NAME_FIELD_NUMBER: _ClassVar[int]
    ARGUMENTS_JSON_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    ALGORITHM_ID_FIELD_NUMBER: _ClassVar[int]
    role: str
    tool_name: str
    arguments_json: str
    reason: str
    algorithm_id: str
    def __init__(self, role: _Optional[str] = ..., tool_name: _Optional[str] = ..., arguments_json: _Optional[str] = ..., reason: _Optional[str] = ..., algorithm_id: _Optional[str] = ...) -> None: ...

class CallAsServiceAccountReply(_message.Message):
    __slots__ = ("outcome", "prepared_call_id", "answer_json")
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    PREPARED_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    ANSWER_JSON_FIELD_NUMBER: _ClassVar[int]
    outcome: str
    prepared_call_id: str
    answer_json: str
    def __init__(self, outcome: _Optional[str] = ..., prepared_call_id: _Optional[str] = ..., answer_json: _Optional[str] = ...) -> None: ...

class DataEligibility(_message.Message):
    __slots__ = ("uses", "buyer_revenue_below", "buyer_revenue_at_least", "buyer_revenue_currency_code")
    USES_FIELD_NUMBER: _ClassVar[int]
    BUYER_REVENUE_BELOW_FIELD_NUMBER: _ClassVar[int]
    BUYER_REVENUE_AT_LEAST_FIELD_NUMBER: _ClassVar[int]
    BUYER_REVENUE_CURRENCY_CODE_FIELD_NUMBER: _ClassVar[int]
    uses: _containers.RepeatedScalarFieldContainer[DataUse]
    buyer_revenue_below: Decimal
    buyer_revenue_at_least: Decimal
    buyer_revenue_currency_code: str
    def __init__(self, uses: _Optional[_Iterable[_Union[DataUse, str]]] = ..., buyer_revenue_below: _Optional[_Union[Decimal, _Mapping]] = ..., buyer_revenue_at_least: _Optional[_Union[Decimal, _Mapping]] = ..., buyer_revenue_currency_code: _Optional[str] = ...) -> None: ...

class ReadKeptStateRequest(_message.Message):
    __slots__ = ("name",)
    NAME_FIELD_NUMBER: _ClassVar[int]
    name: str
    def __init__(self, name: _Optional[str] = ...) -> None: ...

class ReadKeptStateReply(_message.Message):
    __slots__ = ("value", "version", "written_before_this_start", "written_before_a_restore")
    VALUE_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    WRITTEN_BEFORE_THIS_START_FIELD_NUMBER: _ClassVar[int]
    WRITTEN_BEFORE_A_RESTORE_FIELD_NUMBER: _ClassVar[int]
    value: bytes
    version: int
    written_before_this_start: bool
    written_before_a_restore: bool
    def __init__(self, value: _Optional[bytes] = ..., version: _Optional[int] = ..., written_before_this_start: bool = ..., written_before_a_restore: bool = ...) -> None: ...

class WriteKeptStateRequest(_message.Message):
    __slots__ = ("name", "value", "expected_version")
    NAME_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_VERSION_FIELD_NUMBER: _ClassVar[int]
    name: str
    value: bytes
    expected_version: int
    def __init__(self, name: _Optional[str] = ..., value: _Optional[bytes] = ..., expected_version: _Optional[int] = ...) -> None: ...

class WriteKeptStateReply(_message.Message):
    __slots__ = ("version",)
    VERSION_FIELD_NUMBER: _ClassVar[int]
    version: int
    def __init__(self, version: _Optional[int] = ...) -> None: ...

class DeleteKeptStateRequest(_message.Message):
    __slots__ = ("name", "expected_version")
    NAME_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_VERSION_FIELD_NUMBER: _ClassVar[int]
    name: str
    expected_version: int
    def __init__(self, name: _Optional[str] = ..., expected_version: _Optional[int] = ...) -> None: ...

class DeleteKeptStateReply(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ListKeptStateRequest(_message.Message):
    __slots__ = ("prefix", "cursor")
    PREFIX_FIELD_NUMBER: _ClassVar[int]
    CURSOR_FIELD_NUMBER: _ClassVar[int]
    prefix: str
    cursor: str
    def __init__(self, prefix: _Optional[str] = ..., cursor: _Optional[str] = ...) -> None: ...

class ListKeptStateReply(_message.Message):
    __slots__ = ("entries", "next_cursor")
    ENTRIES_FIELD_NUMBER: _ClassVar[int]
    NEXT_CURSOR_FIELD_NUMBER: _ClassVar[int]
    entries: _containers.RepeatedCompositeFieldContainer[KeptStateEntry]
    next_cursor: str
    def __init__(self, entries: _Optional[_Iterable[_Union[KeptStateEntry, _Mapping]]] = ..., next_cursor: _Optional[str] = ...) -> None: ...

class KeptStateEntry(_message.Message):
    __slots__ = ("name", "version", "written_before_this_start", "written_before_a_restore")
    NAME_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    WRITTEN_BEFORE_THIS_START_FIELD_NUMBER: _ClassVar[int]
    WRITTEN_BEFORE_A_RESTORE_FIELD_NUMBER: _ClassVar[int]
    name: str
    version: int
    written_before_this_start: bool
    written_before_a_restore: bool
    def __init__(self, name: _Optional[str] = ..., version: _Optional[int] = ..., written_before_this_start: bool = ..., written_before_a_restore: bool = ...) -> None: ...

class NowRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NowReply(_message.Message):
    __slots__ = ("now_ns", "source")
    NOW_NS_FIELD_NUMBER: _ClassVar[int]
    SOURCE_FIELD_NUMBER: _ClassVar[int]
    now_ns: int
    source: ClockSource
    def __init__(self, now_ns: _Optional[int] = ..., source: _Optional[_Union[ClockSource, str]] = ...) -> None: ...

class IssueAgentTokenRequest(_message.Message):
    __slots__ = ("page_assertion",)
    PAGE_ASSERTION_FIELD_NUMBER: _ClassVar[int]
    page_assertion: CallerAssertion
    def __init__(self, page_assertion: _Optional[_Union[CallerAssertion, _Mapping]] = ...) -> None: ...

class IssueAgentTokenReply(_message.Message):
    __slots__ = ("access_token", "expires_in_seconds", "delegation_expires_at_ns", "mcp_url")
    ACCESS_TOKEN_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_IN_SECONDS_FIELD_NUMBER: _ClassVar[int]
    DELEGATION_EXPIRES_AT_NS_FIELD_NUMBER: _ClassVar[int]
    MCP_URL_FIELD_NUMBER: _ClassVar[int]
    access_token: str
    expires_in_seconds: int
    delegation_expires_at_ns: int
    mcp_url: str
    def __init__(self, access_token: _Optional[str] = ..., expires_in_seconds: _Optional[int] = ..., delegation_expires_at_ns: _Optional[int] = ..., mcp_url: _Optional[str] = ...) -> None: ...

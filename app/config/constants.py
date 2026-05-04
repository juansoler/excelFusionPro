APP_NAME = "Excel Fusion Pro Portable"
APP_VERSION = "2.0.0"

SUPPORTED_EXTENSIONS = (".xls", ".xlsx", ".xlsm")

MAX_FILE_SIZE_MB = 500
MAX_FILES = 200
MAX_ROWS = 500000
MAX_COLUMNS = 200

PREVIEW_ROWS = 100
HEADER_SCAN_ROWS = 30

CONFIDENCE_STRONG = 90
CONFIDENCE_PROBABLE = 75
CONFIDENCE_WEAK = 60

# --- Issue Types ---
ISSUE_FILE_NOT_COMPATIBLE = "FILE_NOT_COMPATIBLE"
ISSUE_FILE_CORRUPT = "FILE_CORRUPT"
ISSUE_FILE_TOO_LARGE = "FILE_TOO_LARGE"
ISSUE_FILE_EMPTY = "FILE_EMPTY"
ISSUE_SHEET_EMPTY = "SHEET_EMPTY"
ISSUE_NO_HEADERS = "NO_HEADERS"
ISSUE_DUPLICATE_HEADERS = "DUPLICATE_HEADERS"
ISSUE_MISSING_KEY_COLUMN = "MISSING_KEY_COLUMN"
ISSUE_MIXED_TYPES = "MIXED_TYPES"
ISSUE_INVALID_VALUES = "INVALID_VALUES"
ISSUE_DUPLICATE_ROWS = "DUPLICATE_ROWS"
ISSUE_TRUNCATED_DATA = "TRUNCATED_DATA"
ISSUE_ENCODING_ERROR = "ENCODING_ERROR"
ISSUE_FORMULA_ERROR = "FORMULA_ERROR"
ISSUE_PROTECTED_SHEET = "PROTECTED_SHEET"
ISSUE_MERGED_CELLS = "MERGED_CELLS"
ISSUE_HIDDEN_ROWS = "HIDDEN_ROWS"
ISSUE_HIDDEN_COLUMNS = "HIDDEN_COLUMNS"
ISSUE_DATA_LOSS_RISK = "DATA_LOSS_RISK"
ISSUE_UNKNOWN = "UNKNOWN"

# --- Action Types ---
ACTION_KEEP_COLUMN = "KEEP_COLUMN"
ACTION_DROP_COLUMN = "DROP_COLUMN"
ACTION_RENAME_COLUMN = "RENAME_COLUMN"
ACTION_MERGE_COLUMN = "MERGE_COLUMN"
ACTION_CREATE_COLUMN = "CREATE_COLUMN"
ACTION_FILL_DEFAULT = "FILL_DEFAULT"
ACTION_CONVERT_TYPE = "CONVERT_TYPE"
ACTION_APPLY_TRANSFORM = "APPLY_TRANSFORM"
ACTION_EXCLUDE_FILE = "EXCLUDE_FILE"
ACTION_EXCLUDE_SHEET = "EXCLUDE_SHEET"
ACTION_EXCLUDE_ROWS = "EXCLUDE_ROWS"
ACTION_ACCEPT_SUGGESTION = "ACCEPT_SUGGESTION"
ACTION_REJECT_SUGGESTION = "REJECT_SUGGESTION"

# --- Merge Modes ---
MERGE_VERTICAL = "vertical"
MERGE_BY_KEY = "by_key"
MERGE_WITH_TEMPLATE = "with_template"
MERGE_CONSERVATIVE = "conservative"
MERGE_COMPLETE = "complete"

# --- Validation Types ---
VALIDATION_EMAIL = "email"
VALIDATION_PHONE = "phone"
VALIDATION_NIF = "nif"
VALIDATION_NIE = "nie"
VALIDATION_CIF = "cif"
VALIDATION_DNI = "dni"
VALIDATION_POSTAL_CODE = "postal_code"
VALIDATION_IBAN = "iban"
VALIDATION_URL = "url"
VALIDATION_DATE = "date"
VALIDATION_NUMERIC = "numeric"
VALIDATION_REQUIRED = "required"

# --- Transformation Types ---
TRANSFORM_TRIM = "trim"
TRANSFORM_LOWERCASE = "lowercase"
TRANSFORM_UPPERCASE = "uppercase"
TRANSFORM_TITLE = "title"
TRANSFORM_STRIP_ACCENTS = "strip_accents"
TRANSFORM_REMOVE_SPECIAL = "remove_special"
TRANSFORM_NORMALIZE_WHITESPACE = "normalize_whitespace"
TRANSFORM_REMOVE_PREFIX = "remove_prefix"
TRANSFORM_REMOVE_SUFFIX = "remove_suffix"
TRANSFORM_REPLACE = "replace"
TRANSFORM_PAD_ZEROS = "pad_zeros"
TRANSFORM_SPLIT = "split"
TRANSFORM_CONCAT = "concat"
TRANSFORM_EXTRACT_DIGITS = "extract_digits"
TRANSFORM_EXTRACT_LETTERS = "extract_letters"
TRANSFORM_FORMAT_DATE = "format_date"
TRANSFORM_FORMAT_NUMBER = "format_number"

# --- Abbreviation Map ---
ABBREVIATION_MAP = {
    "nif": "nif",
    "cif": "cif",
    "nie": "nie",
    "dni": "dni",
    "num": "numero",
    "nº": "numero",
    "nro": "numero",
    "nro.": "numero",
    "no": "numero",
    "no.": "numero",
    "tel": "telefono",
    "telf": "telefono",
    "tlf": "telefono",
    "tfno": "telefono",
    "movil": "telefono",
    "móvil": "telefono",
    "mov": "telefono",
    "dir": "direccion",
    "direc": "direccion",
    "dom": "domicilio",
    "cp": "codigo_postal",
    "pob": "poblacion",
    "loc": "localidad",
    "mun": "municipio",
    "prov": "provincia",
    "ref": "referencia",
    "cod": "codigo",
    "obs": "observaciones",
    "desc": "descripcion",
    "cta": "cuenta",
    "ccc": "cuenta",
    "imp": "importe",
    "tot": "total",
    "amt": "importe",
    "fch": "fecha",
    "email": "email",
    "mail": "email",
    "correo": "email",
    "e-mail": "email",
    "nombre": "nombre",
    "name": "nombre",
    "apellido": "apellido",
    "apellidos": "apellidos",
    "surname": "apellido",
    "razon_social": "razon_social",
    "entity": "entidad",
    "company": "empresa",
    "phone": "telefono",
    "address": "direccion",
    "city": "poblacion",
    "country": "pais",
    "zip": "codigo_postal",
    "iban": "iban",
    "swift": "bic",
    "bic": "bic",
    "amount": "importe",
    "price": "importe",
    "cost": "importe",
    "value": "importe",
    "date": "fecha",
    "nota": "observaciones",
    "comentario": "observaciones",
    "comentarios": "observaciones",
    "comments": "observaciones",
}

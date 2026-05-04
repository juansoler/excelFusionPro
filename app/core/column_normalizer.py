import unicodedata
import re
from typing import Optional


class ColumnNormalizer:
    ABBREVIATION_MAP: dict[str, str] = {
        "nº": "numero",
        "núm": "numero",
        "num": "numero",
        "nro": "numero",
        "nro.": "numero",
        "no.": "numero",
        "no": "numero",
        "tel": "telefono",
        "telf": "telefono",
        "tlf": "telefono",
        "tfno": "telefono",
        "movil": "telefono",
        "móvil": "telefono",
        "cel": "telefono",
        "cellular": "telefono",
        "phone": "telefono",
        "email": "email",
        "correo": "email",
        "mail": "email",
        "e-mail": "email",
        "dir": "direccion",
        "dirección": "direccion",
        "domicilio": "direccion",
        "address": "direccion",
        "cp": "codigo postal",
        "zip": "codigo postal",
        "dni": "documento",
        "nif": "documento",
        "cif": "documento",
        "nie": "documento",
        "cta": "cuenta",
        "c/c": "cuenta",
        "iban": "cuenta",
        "ccc": "cuenta",
        "ref": "referencia",
        "cod": "codigo",
        "id": "identificador",
        "obs": "observaciones",
        "notas": "observaciones",
        "fec": "fecha",
        "fch": "fecha",
        "date": "fecha",
        "imp": "importe",
        "tot": "total",
        "amt": "importe",
        "import": "importe",
        "amount": "importe",
        "pvp": "precio",
        "prc": "precio",
        "price": "precio",
        "cost": "importe",
        "nombre": "nombre",
        "name": "nombre",
        "apellido": "apellido",
        "apellidos": "apellidos",
        "surname": "apellido",
        "desc": "descripcion",
        "comentario": "observaciones",
        "comentarios": "observaciones",
        "comments": "observaciones",
        "nota": "observaciones",
        "razon_social": "razon social",
        "company": "empresa",
        "entity": "entidad",
        "prov": "provincia",
        "pob": "poblacion",
        "loc": "localidad",
        "mun": "municipio",
        "city": "poblacion",
        "country": "pais",
        "bic": "bic",
        "swift": "bic",
        "dom": "domicilio",
        "direc": "direccion",
        "value": "importe",
    }

    def __init__(self, abbreviation_map: Optional[dict] = None):
        if abbreviation_map is None:
            self.abbreviation_map = dict(self.ABBREVIATION_MAP)
        else:
            self.abbreviation_map = dict(abbreviation_map)

    def normalize(self, name: str) -> str:
        if not isinstance(name, str):
            name = str(name)
        name = name.lower().strip()
        name = self.remove_accents(name)
        name = self.replace_abbreviations(name)
        name = self.clean_special_chars(name)
        name = re.sub(r"\s+", " ", name)
        name = name.strip()
        return name

    def normalize_batch(self, names: list[str]) -> list[str]:
        return [self.normalize(name) for name in names]

    def remove_accents(self, text: str) -> str:
        nfkd = unicodedata.normalize("NFKD", text)
        return "".join(c for c in nfkd if not unicodedata.combining(c))

    def replace_abbreviations(self, text: str) -> str:
        words = text.split()
        replaced = []
        for word in words:
            clean_word = word.strip(".,;:()[]{}!¿?¡")
            if clean_word in self.abbreviation_map:
                replaced.append(self.abbreviation_map[clean_word])
            else:
                replaced.append(word)
        return " ".join(replaced)

    def clean_special_chars(self, text: str) -> str:
        text = re.sub(r"[^a-z0-9\s_]", "", text)
        return text

    def get_normalized_map(self, names: list[str]) -> dict:
        return {name: self.normalize(name) for name in names}

    def are_equivalent(self, name1: str, name2: str) -> bool:
        return self.normalize(name1) == self.normalize(name2)

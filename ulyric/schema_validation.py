"""Local JSON Schema validation; no network retrieval or author data logging."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource


class OfflineSchemas:
    def __init__(self, schema_dir):
        self.schemas = {}
        resources = {}
        for path in sorted(Path(schema_dir).glob('*.schema.json')):
            schema = json.loads(path.read_text(encoding='utf-8'))
            Draft202012Validator.check_schema(schema)
            self.schemas[path.name] = schema
            if '$id' in schema:
                uri = schema['$id']
                if uri in resources:
                    raise ValueError('duplicate schema identifier')
                resources[uri] = Resource.from_contents(schema)
        if not self.schemas:
            raise ValueError('no local schemas')
        self.registry = Registry().with_resources(resources.items())

    def validate(self, filename, data):
        """Return only validation keywords, never instance values or paths."""
        validator = Draft202012Validator(self.schemas[filename], registry=self.registry,
                                         format_checker=FormatChecker())
        return sorted(str(error.validator) for error in validator.iter_errors(data))

    def require(self, filename, data):
        if self.validate(filename, data):
            raise ValueError('document violates local schema')

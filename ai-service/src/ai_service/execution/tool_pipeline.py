from dataclasses import dataclass

from pandas.testing import assert_frame_equal


@dataclass(frozen=True)
class ToolPipeline:
    processors: tuple
    target: str
    id_columns: tuple[str, ...]
    input_columns: tuple[str, ...]
    output_columns: tuple[str, ...]

    def transform(self, data):
        if tuple(data.columns) != self.input_columns:
            raise ValueError("Schema không khớp pipeline đã lưu.")
        output = data.copy()
        for processor in self.processors:
            output = processor.transform(output)
        if not output.index.equals(data.index) or tuple(output.columns) != self.output_columns:
            raise ValueError("Pipeline làm thay đổi row ID hoặc schema đã chốt.")
        protected = [self.target, *self.id_columns]
        try:
            assert_frame_equal(data[protected], output[protected])
        except (AssertionError, KeyError) as error:
            raise ValueError("Pipeline thay đổi target/ID.") from error
        return output

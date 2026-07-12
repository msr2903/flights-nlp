"""Tests for the flights_nlp CLI."""

from click.testing import CliRunner

from flights_nlp.cli import main


runner = CliRunner()


class TestCLIJson:
    def test_basic_query(self):
        result = runner.invoke(main, ["Tokyo to Sapporo tomorrow"])
        assert result.exit_code == 0
        assert '"Tokyo"' in result.output
        assert '"Sapporo"' in result.output

    def test_no_pretty(self):
        result = runner.invoke(main, ["Tokyo to Sapporo tomorrow", "--no-pretty"])
        assert result.exit_code == 0
        # Should be single line (no indentation)
        lines = result.output.strip().split("\n")
        assert len(lines) == 1


class TestCLITable:
    def test_table_format(self):
        result = runner.invoke(main, ["Tokyo to Sapporo tomorrow", "--format", "table"])
        assert result.exit_code == 0
        assert "Origin" in result.output
        assert "Destination" in result.output
        assert "Tokyo" in result.output
        assert "Sapporo" in result.output


class TestCLIErrors:
    def test_empty_query(self):
        result = runner.invoke(main, [""])
        assert result.exit_code == 1

    def test_no_route(self):
        result = runner.invoke(main, ["3 adults tomorrow"])
        assert result.exit_code == 1
        assert "Error" in result.output

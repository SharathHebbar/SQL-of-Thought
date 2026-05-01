"""
main.py
-------
Interactive CLI for the SQL-of-Thought agent.
Uses Rich for beautiful terminal output.

Usage:
  python main.py                    # interactive REPL
  python main.py --question "..."   # single question
  python main.py --demo             # run built-in demo questions
"""

import argparse
import sys
import duckdb

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.syntax import Syntax
from rich.markdown import Markdown
from rich import box
from rich.text import Text
from rich.rule import Rule

from dataset_loader import setup, get_schema_info, format_schema_for_prompt
from sql_of_thought import SQLofThoughtAgent

console = Console()

DEMO_QUESTIONS = [
    "What is the survival rate for each passenger class on the Titanic?",
    "Which day of the week has the highest average tip percentage in the tips dataset?",
    "What were the top 5 months with the most airline passengers across all years?",
    "What is the average price of diamonds for each cut quality, ordered from best to worst cut?",
    "How does the body mass of penguins differ by species and sex?",
    "On the Titanic, did women survive at a higher rate than men in each class?",
]


def print_banner():
    console.print()
    console.print(Panel.fit(
        "[bold cyan]SQL of Thought[/bold cyan]  🧠→🦆→📊\n"
        "[dim]Natural language → Chain-of-Thought reasoning → DuckDB SQL → Insights[/dim]\n"
        "[dim]Powered by Groq LLM + DuckDB + Open Source Datasets[/dim]",
        border_style="cyan",
        padding=(1, 4),
    ))
    console.print()


def print_result(result: dict):
    console.print()

    # ── Thought ──────────────────────────────────────────────────────────────
    console.print(Rule("[bold yellow]🧠 Chain-of-Thought Reasoning[/bold yellow]", style="yellow"))
    console.print()
    console.print(Panel(
        result["thought"],
        border_style="yellow",
        padding=(0, 2),
    ))

    # ── SQL ───────────────────────────────────────────────────────────────────
    console.print()
    console.print(Rule("[bold green]📝 Generated SQL[/bold green]", style="green"))
    console.print()
    if result["sql"]:
        sql_display = Syntax(
            result["sql"],
            "sql",
            theme="monokai",
            line_numbers=False,
            padding=(1, 2),
        )
        console.print(Panel(sql_display, border_style="green", padding=(0, 0)))

    if result["attempts"] > 1:
        console.print(f"  [dim]⚠ Took {result['attempts']} attempts (self-corrected)[/dim]")

    # ── Error ─────────────────────────────────────────────────────────────────
    if result["error"]:
        console.print()
        console.print(Panel(
            f"[red]✗ Error after {result['attempts']} attempts:[/red]\n{result['error']}",
            border_style="red",
        ))
        return

    # ── Results table ─────────────────────────────────────────────────────────
    console.print()
    console.print(Rule("[bold blue]📊 Query Results[/bold blue]", style="blue"))
    console.print()

    rows = result["rows"]
    cols = result["columns"]

    if not rows:
        console.print("  [dim]No rows returned.[/dim]")
    else:
        table = Table(
            box=box.ROUNDED,
            show_header=True,
            header_style="bold blue",
            border_style="dim blue",
            row_styles=["", "dim"],
        )
        for col in cols:
            table.add_column(col, overflow="fold", max_width=30)

        max_rows = 20
        for row in rows[:max_rows]:
            table.add_row(*[str(v) if v is not None else "NULL" for v in row])

        console.print(table)

        if len(rows) > max_rows:
            console.print(f"  [dim]... and {len(rows) - max_rows} more rows[/dim]")

    # ── Explanation ───────────────────────────────────────────────────────────
    console.print()
    console.print(Rule("[bold magenta]💡 Interpretation[/bold magenta]", style="magenta"))
    console.print()
    console.print(Panel(
        result["explanation"],
        border_style="magenta",
        padding=(0, 2),
    ))
    console.print()


def run_interactive(agent: SQLofThoughtAgent):
    console.print("[dim]Type your question and press Enter. Type [bold]exit[/bold] to quit.[/dim]")
    console.print("[dim]Type [bold]demo[/bold] to run example questions. Type [bold]tables[/bold] to see schema.[/dim]")
    console.print()

    while True:
        try:
            console.print(Rule(style="dim"))
            question = console.input("[bold cyan]❓ Your question:[/bold cyan] ").strip()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Goodbye![/dim]")
            break

        if not question:
            continue

        if question.lower() in ("exit", "quit", "q"):
            console.print("[dim]Goodbye![/dim]")
            break

        if question.lower() == "demo":
            run_demo(agent)
            continue

        if question.lower() in ("tables", "schema"):
            console.print(f"\n[dim]{agent.schema_str}[/dim]")
            continue

        console.print(f"\n[dim]🔄 Thinking...[/dim]")
        result = agent.ask(question)
        print_result(result)


def run_demo(agent: SQLofThoughtAgent):
    console.print()
    console.print(Panel(
        "[bold]Running demo questions...[/bold]\n"
        + "\n".join(f"  {i+1}. {q}" for i, q in enumerate(DEMO_QUESTIONS)),
        title="Demo Mode",
        border_style="cyan",
    ))

    for i, question in enumerate(DEMO_QUESTIONS, 1):
        console.print()
        console.print(Panel(
            f"[bold]Question {i}/{len(DEMO_QUESTIONS)}:[/bold] {question}",
            border_style="cyan",
        ))
        console.print("[dim]🔄 Thinking...[/dim]")
        result = agent.ask(question)
        print_result(result)

        if i < len(DEMO_QUESTIONS):
            try:
                console.input("[dim]Press Enter for next question...[/dim]")
            except (KeyboardInterrupt, EOFError):
                break


def main():
    parser = argparse.ArgumentParser(description="SQL-of-Thought: Natural language to SQL via Groq + DuckDB")
    parser.add_argument("--question", "-q", type=str, help="Single question to answer")
    parser.add_argument("--demo", action="store_true", help="Run built-in demo questions")
    parser.add_argument("--model", default="llama-3.3-70b-versatile", help="Groq model to use")
    parser.add_argument("--db", default="data/warehouse.duckdb", help="DuckDB file path")
    args = parser.parse_args()

    print_banner()

    # Setup datasets + DuckDB
    console.print("[bold]Step 1:[/bold] Setting up datasets and DuckDB warehouse...")
    con = setup(verbose=True)

    # Get schema
    schema = get_schema_info(con)
    schema_str = format_schema_for_prompt(schema)

    # Init agent
    console.print(f"[bold]Step 2:[/bold] Initializing Groq agent ([cyan]{args.model}[/cyan])...\n")
    agent = SQLofThoughtAgent(con=con, schema_str=schema_str, model=args.model)

    # Run
    if args.demo:
        run_demo(agent)
    elif args.question:
        console.print(Panel(f"[bold]Question:[/bold] {args.question}", border_style="cyan"))
        console.print("[dim]🔄 Thinking...[/dim]")
        result = agent.ask(args.question)
        print_result(result)
    else:
        run_interactive(agent)

    con.close()


if __name__ == "__main__":
    main()
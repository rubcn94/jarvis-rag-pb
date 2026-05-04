#!/usr/bin/env python3
"""CLI interface for efficient RAG system."""
import os
import subprocess
import sys


def _bootstrap():
    _REQUIRED = [
        ("click",                 "click>=8.1.7"),
        ("rich",                  "rich>=13.7.0"),
        ("faiss",                 "faiss-cpu>=1.12.0"),
        ("sentence_transformers", "sentence-transformers>=2.3.1"),
        ("rank_bm25",             "rank-bm25>=0.2.2"),
        ("numpy",                 "numpy>=1.24.3"),
        ("tiktoken",              "tiktoken>=0.5.2"),
        ("tqdm",                  "tqdm>=4.66.1"),
        ("requests",              "requests>=2.31.0"),
    ]
    missing = []
    for mod, pkg in _REQUIRED:
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    if missing:
        print("Instalando dependencias del CLI...")
        for pkg in missing:
            print(f"  • {pkg}")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install"] + missing)
        except subprocess.CalledProcessError as e:
            print(f"[ERROR] {e}\nInstala manualmente: pip install -r requirements_minimal.txt")
            sys.exit(1)
        os.execv(sys.executable, [sys.executable] + sys.argv)


_bootstrap()

import click
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from rag_pipeline import RAGPipeline

console = Console()


@click.group()
def cli():
    """Efficient RAG - Token-optimized retrieval augmented generation."""
    pass


@cli.command()
@click.argument("files", nargs=-1, type=click.Path(exists=True), required=True)
@click.option("--chunk-size", default=300, help="Tokens per chunk")
@click.option("--overlap", default=30, help="Token overlap between chunks")
def ingest(files, chunk_size, overlap):
    """Ingest documents into vector store."""
    console.print(f"[bold blue]Ingesting {len(files)} file(s)...[/bold blue]")

    pipeline = RAGPipeline(chunk_size=chunk_size, chunk_overlap=overlap)
    stats = pipeline.ingest(list(files))

    table = Table(title="Ingestion Complete")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Total Chunks", str(stats["chunks"]))
    table.add_row("Total Tokens", str(stats["tokens"]))
    table.add_row("Avg Tokens/Chunk", f"{stats['tokens'] / stats['chunks']:.1f}")

    console.print(table)


@cli.command()
@click.argument("question")
@click.option("--provider", default="ollama", help="LLM provider (ollama/openai/anthropic)")
@click.option("--model", default="llama3.2:3b", help="Model name")
@click.option("--api-key", envvar="OPENAI_API_KEY", help="API key (or set env var)")
@click.option("--top-k", default=5, help="Number of chunks to retrieve")
@click.option("--context-budget", default=1500, help="Max tokens for context")
@click.option("--temp", default=0.0, help="Temperature (0-1)")
@click.option("--debug", is_flag=True, help="Show debug information")
@click.option("--no-cache", is_flag=True, help="Disable response caching")
def query(question, provider, model, api_key, top_k, context_budget, temp, debug, no_cache):
    """Query the RAG system."""
    pipeline = RAGPipeline(
        llm_provider=provider,
        llm_model=model,
        api_key=api_key,
        debug=debug
    )

    console.print(f"\n[bold cyan]Question:[/bold cyan] {question}\n")

    with console.status("[bold green]Retrieving and generating...", spinner="dots"):
        result = pipeline.query(
            question,
            top_k=top_k,
            context_budget=context_budget,
            temperature=temp,
            use_cache=not no_cache,
            debug=debug
        )

    # Display answer
    console.print(Panel(
        Markdown(result["answer"]),
        title="[bold green]Answer[/bold green]",
        border_style="green"
    ))

    # Display metrics
    metrics = Table(title="Query Metrics", show_header=False)
    metrics.add_column("Metric", style="cyan")
    metrics.add_column("Value", style="yellow")

    metrics.add_row("Chunks Retrieved", str(result["chunks_retrieved"]))
    metrics.add_row("Chunks Used", str(result["chunks_used"]))
    metrics.add_row("Context Tokens", str(result["tokens_context"]))
    metrics.add_row("Total Tokens", str(result["tokens_total"]))
    metrics.add_row("Latency", f"{result['latency_ms']:.2f}ms")
    metrics.add_row("Cached", "✓" if result["cached"] else "✗")

    console.print(metrics)

    # Debug info
    if debug and "_debug" in result:
        console.print("\n[bold yellow]Retrieved Chunks:[/bold yellow]")
        for i, chunk in enumerate(result["_debug"]["retrieved_chunks"], 1):
            console.print(f"\n[cyan]{i}. Distance: {chunk['distance']:.4f}[/cyan]")
            console.print(chunk["content"])


@cli.command()
def stats():
    """Show vector store statistics."""
    pipeline = RAGPipeline()
    stats = pipeline.stats()

    table = Table(title="Vector Store Statistics")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Total Chunks", str(stats["total_chunks"]))
    table.add_row("Embedding Dimension", str(stats["dimension"]))
    table.add_row("Total Tokens", str(stats["total_tokens"]))

    console.print(table)


@cli.command()
@click.confirmation_option(prompt="Are you sure you want to clear the vector store?")
def clear():
    """Clear the vector store."""
    pipeline = RAGPipeline()
    pipeline.clear()
    console.print("[bold green]Vector store cleared successfully[/bold green]")


@cli.command()
@click.argument("question")
@click.option("--provider", default="ollama")
@click.option("--model", default="llama3.2:3b")
@click.option("--api-key", envvar="OPENAI_API_KEY")
def inspect(question, provider, model, api_key):
    """Inspect retrieved chunks without LLM call."""
    pipeline = RAGPipeline(
        llm_provider=provider,
        llm_model=model,
        api_key=api_key
    )

    # Retrieve only
    query_embedding = pipeline.embedder.embed(question)
    retrieved = pipeline.vector_store.search(query_embedding, k=5)

    if not retrieved:
        console.print("[yellow]No chunks found[/yellow]")
        return

    console.print(f"\n[bold cyan]Retrieved {len(retrieved)} chunks for:[/bold cyan] {question}\n")

    for i, (chunk, distance) in enumerate(retrieved, 1):
        console.print(Panel(
            f"{chunk['content']}\n\n[dim]Source: {chunk['metadata'].get('filename', 'Unknown')}[/dim]",
            title=f"[bold]Chunk {i}[/bold] | Distance: {distance:.4f} | Tokens: {chunk['tokens']}",
            border_style="blue"
        ))


if __name__ == "__main__":
    cli()

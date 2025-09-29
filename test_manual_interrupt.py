"""
Manual testing script for interrupt/resume patterns in Product Oracle v2.
This script allows interactive testing of the human-in-the-loop functionality.
"""

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Optional

from langchain_core.messages import HumanMessage, AIMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.markdown import Markdown
from rich.syntax import Syntax
import json

# Import the components we're testing
from src.main import build_main_graph, initialize_subgraphs
from src.llm_factory import create_llm

# Rich console for pretty output
console = Console()


class InteractiveGraphTester:
    """Interactive tester for the Product Oracle graph with interrupts."""
    
    def __init__(self):
        """Initialize the tester with real components."""
        self.checkpointer = MemorySaver()
        self.llm = create_llm(temperature=0.1)
        self.subgraphs = initialize_subgraphs()
        self.graph = build_main_graph(self.subgraphs)
        self.current_thread_id = None
        self.current_config = None
        
    def create_initial_state(self, query: str) -> dict:
        """Create initial state for testing."""
        current_datetime = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        
        return {
            "user_query": query,
            "messages": [HumanMessage(content=query)],
            "investigation_objective": None,
            "investigation_tasks": None,
            "final_report": None,
            "selected_agents": [],
            "investigation_complete": False,
            "approval_status": None,
            "user_feedback": None,
            "context": {},
            "context_questions": None,
            "date": current_datetime,
            # These would normally be loaded from files
            "product_context_summary": "CrossnoKaye Product Context (simulated)",
            "product_manager_context_summary": "PM Context (simulated)",
            "data_sources": ["hubspot", "slack", "jira", "pendo"],
            "revision_feedback": None,
            "revision_count": 0,
            "intro": None,
            "agent_insights": None,
            "recommendations": None,
            "approval_history": None,
            "structured_response": None,
            "remaining_steps": None,
            "tool_call_appendix": []
        }
    
    def display_interrupt(self, interrupt_info):
        """Display interrupt information in a formatted way."""
        console.print("\n" + "="*60)
        console.print(Panel.fit("🛑 [bold red]INTERRUPT DETECTED[/bold red]", border_style="red"))
        
        # Parse interrupt value
        interrupt_value = interrupt_info.value if hasattr(interrupt_info, 'value') else interrupt_info
        
        if isinstance(interrupt_value, dict):
            if "questions" in interrupt_value:
                # Context clarification interrupt
                console.print("\n[yellow]Type: Context Clarification[/yellow]")
                if "message" in interrupt_value:
                    console.print(f"\n[cyan]Message:[/cyan] {interrupt_value['message']}")
                
                if interrupt_value.get("questions"):
                    console.print("\n[cyan]Questions to clarify:[/cyan]")
                    for i, q in enumerate(interrupt_value["questions"], 1):
                        console.print(f"  {i}. {q}")
                        
            elif "plan" in interrupt_value:
                # Plan approval interrupt
                console.print("\n[yellow]Type: Plan Approval Request[/yellow]")
                if "message" in interrupt_value:
                    console.print(f"\n[cyan]Message:[/cyan] {interrupt_value['message']}")
                
                console.print("\n[cyan]Investigation Plan:[/cyan]")
                console.print(Panel(interrupt_value["plan"], border_style="green"))
                
                if "selected_agents" in interrupt_value:
                    console.print(f"\n[cyan]Selected Agents:[/cyan] {', '.join(interrupt_value['selected_agents'])}")
            else:
                # Generic interrupt
                console.print("\n[yellow]Interrupt Data:[/yellow]")
                console.print(json.dumps(interrupt_value, indent=2))
        else:
            console.print(f"\n[yellow]Interrupt Value:[/yellow] {interrupt_value}")
        
        console.print("\n" + "="*60)
    
    def display_state_summary(self, state: dict):
        """Display a summary of the current state."""
        table = Table(title="Current State Summary", show_header=True, header_style="bold magenta")
        table.add_column("Field", style="cyan")
        table.add_column("Value", style="white")
        
        # Key fields to display
        fields_to_show = [
            ("User Query", state.get("user_query", "N/A")),
            ("Investigation Objective", state.get("investigation_objective", "Not set")),
            ("Selected Agents", ", ".join(state.get("selected_agents", [])) or "None"),
            ("Investigation Complete", str(state.get("investigation_complete", False))),
            ("Approval Status", state.get("approval_status", "N/A")),
            ("Revision Count", str(state.get("revision_count", 0))),
            ("Messages Count", str(len(state.get("messages", [])))),
        ]
        
        # Show investigation tasks if present
        if state.get("investigation_tasks"):
            tasks_summary = f"{len(state['investigation_tasks'])} tasks defined"
            fields_to_show.append(("Investigation Tasks", tasks_summary))
        
        for field, value in fields_to_show:
            # Truncate long values
            if isinstance(value, str) and len(value) > 50:
                value = value[:47] + "..."
            table.add_row(field, str(value))
        
        console.print(table)
    
    def display_tasks(self, tasks: list):
        """Display investigation tasks in a formatted table."""
        if not tasks:
            console.print("[yellow]No tasks defined yet.[/yellow]")
            return
        
        table = Table(title="Investigation Tasks", show_header=True, header_style="bold cyan")
        table.add_column("ID", style="yellow", width=4)
        table.add_column("Agent", style="magenta", width=10)
        table.add_column("Priority", style="green", width=8)
        table.add_column("Description", style="white")
        table.add_column("Status", style="blue", width=12)
        
        for task in tasks:
            status = "✅ Complete" if task.get("completed") else "⏳ Pending"
            table.add_row(
                str(task.get("id", "?")),
                task.get("agent", "N/A"),
                str(task.get("priority", "?")),
                task.get("description", "No description"),
                status
            )
        
        console.print(table)
    
    async def run_interactive_test(self):
        """Run an interactive test session."""
        console.clear()
        console.print(Panel.fit(
            "[bold cyan]Product Oracle v2 - Interactive Interrupt/Resume Tester[/bold cyan]\n" +
            "This tool allows you to manually test the human-in-the-loop functionality",
            border_style="cyan"
        ))
        
        # Get user query
        console.print("\n[bold]Step 1: Enter Investigation Query[/bold]")
        query = Prompt.ask(
            "Enter your investigation query",
            default="What are our top customer pain points based on recent feedback?"
        )
        
        # Create initial state and config
        initial_state = self.create_initial_state(query)
        self.current_thread_id = f"manual_test_{uuid.uuid4()}"
        self.current_config = {
            "configurable": {"thread_id": self.current_thread_id},
            "recursion_limit": 100
        }
        
        console.print(f"\n[green]✓ Created thread: {self.current_thread_id}[/green]")
        console.print("\n[bold]Starting investigation...[/bold]\n")
        
        # Keep track of iteration count
        iteration = 1
        current_state = initial_state
        
        while True:
            console.print(f"\n[bold magenta]--- Iteration {iteration} ---[/bold magenta]")
            
            # Invoke the graph
            console.print("[yellow]Invoking graph...[/yellow]")
            
            try:
                if iteration == 1:
                    result = self.graph.invoke(current_state, self.current_config)
                else:
                    # After first iteration, we're resuming with Command
                    result = self.graph.invoke(current_state, self.current_config)
                
                # Display state summary
                console.print("\n[bold]State after invocation:[/bold]")
                self.display_state_summary(result)
                
                # Display tasks if present
                if result.get("investigation_tasks"):
                    console.print("\n")
                    self.display_tasks(result["investigation_tasks"])
                
                # Check for interrupt
                if "__interrupt__" in result:
                    interrupt_info = result["__interrupt__"][0]
                    self.display_interrupt(interrupt_info)
                    
                    # Get user input for resume
                    console.print("\n[bold]How would you like to respond?[/bold]")
                    console.print("You can provide natural language input to resume the graph.")
                    
                    # Provide some suggestions based on interrupt type
                    interrupt_value = interrupt_info.value if hasattr(interrupt_info, 'value') else interrupt_info
                    if isinstance(interrupt_value, dict):
                        if "questions" in interrupt_value:
                            console.print("\n[dim]Suggestions:[/dim]")
                            console.print("[dim]- Answer the questions asked[/dim]")
                            console.print("[dim]- Say 'skip' to proceed without additional context[/dim]")
                        elif "plan" in interrupt_value:
                            console.print("\n[dim]Suggestions:[/dim]")
                            console.print("[dim]- Say 'approve' or 'looks good' to approve the plan[/dim]")
                            console.print("[dim]- Request specific changes like 'also check Jira'[/dim]")
                            console.print("[dim]- Say 'focus on X instead' to redirect[/dim]")
                    
                    user_response = Prompt.ask("\n[cyan]Your response[/cyan]")
                    
                    # Resume with user input
                    console.print(f"\n[yellow]Resuming with: '{user_response}'[/yellow]")
                    current_state = Command(resume=user_response)
                    
                    iteration += 1
                    continue
                
                # Check if investigation is complete
                if result.get("investigation_complete") or result.get("final_report"):
                    console.print("\n" + "="*60)
                    console.print(Panel.fit("✅ [bold green]INVESTIGATION COMPLETE[/bold green]", border_style="green"))
                    
                    if result.get("final_report"):
                        console.print("\n[bold]Final Report:[/bold]")
                        report = result["final_report"]
                        if isinstance(report, list):
                            report = report[0] if report else "No report generated"
                        console.print(Panel(str(report), border_style="green"))
                    
                    break
                
                # Check if we should continue (safety check)
                if iteration > 10:
                    console.print("\n[red]Maximum iterations reached. Stopping.[/red]")
                    break
                
                # If no interrupt and not complete, something might be wrong
                if not result.get("investigation_complete"):
                    console.print("\n[yellow]Warning: Graph didn't interrupt or complete. State:[/yellow]")
                    console.print(json.dumps({k: str(v)[:100] for k, v in result.items()}, indent=2))
                    
                    if not Confirm.ask("Continue anyway?"):
                        break
                    
                    current_state = result
                    iteration += 1
                
            except Exception as e:
                console.print(f"\n[bold red]Error during invocation:[/bold red] {str(e)}")
                import traceback
                console.print(traceback.format_exc())
                break
        
        console.print("\n" + "="*60)
        console.print("[bold cyan]Test session complete![/bold cyan]")
        
        # Option to view full state
        if Confirm.ask("\nWould you like to view the full final state?"):
            console.print("\n[bold]Full Final State:[/bold]")
            # Pretty print with limited depth
            state_display = {}
            for key, value in result.items():
                if key == "messages":
                    state_display[key] = f"[{len(value)} messages]"
                elif isinstance(value, str) and len(value) > 200:
                    state_display[key] = value[:200] + "..."
                elif isinstance(value, list) and len(str(value)) > 200:
                    state_display[key] = f"[List with {len(value)} items]"
                else:
                    state_display[key] = value
            
            console.print(json.dumps(state_display, indent=2, default=str))


async def main():
    """Main entry point for the manual tester."""
    tester = InteractiveGraphTester()
    
    while True:
        await tester.run_interactive_test()
        
        console.print("\n")
        if not Confirm.ask("Would you like to run another test?"):
            break
    
    console.print("\n[bold cyan]Thanks for testing! 👋[/bold cyan]")


if __name__ == "__main__":
    # Check if rich is installed
    try:
        import rich
    except ImportError:
        print("Please install 'rich' for better formatting: pip install rich")
        print("Running basic version instead...")
        
        # Run basic version without rich
        async def basic_test():
            from src.main import build_main_graph, initialize_subgraphs
            from src.llm_factory import create_llm
            
            print("\n=== Basic Interrupt/Resume Test ===\n")
            
            checkpointer = MemorySaver()
            subgraphs = initialize_subgraphs()
            graph = build_main_graph(subgraphs)
            
            query = input("Enter investigation query: ")
            
            state = {
                "user_query": query,
                "messages": [HumanMessage(content=query)],
                "investigation_objective": None,
                "investigation_tasks": None,
                "final_report": None,
                "selected_agents": [],
                "investigation_complete": False,
                "approval_status": None,
                "user_feedback": None,
                "context": {},
                "context_questions": None,
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
                "product_context_summary": "Test context",
                "product_manager_context_summary": "Test PM context",
                "data_sources": ["hubspot", "slack", "jira", "pendo"],
                "revision_feedback": None,
                "revision_count": 0,
                "intro": None,
                "agent_insights": None,
                "recommendations": None,
                "approval_history": None,
                "structured_response": None,
                "remaining_steps": None,
                "tool_call_appendix": []
            }
            
            config = {"configurable": {"thread_id": f"test_{uuid.uuid4()}"}}
            
            print("\nInvoking graph...")
            result = graph.invoke(state, config)
            
            while "__interrupt__" in result:
                print("\n=== INTERRUPT DETECTED ===")
                print(json.dumps(result["__interrupt__"][0].value, indent=2))
                
                user_input = input("\nYour response: ")
                result = graph.invoke(Command(resume=user_input), config)
            
            print("\n=== COMPLETE ===")
            if result.get("final_report"):
                print(f"Report: {result['final_report']}")
        
        asyncio.run(basic_test())
    else:
        asyncio.run(main())

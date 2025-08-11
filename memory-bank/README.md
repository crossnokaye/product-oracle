# Product Oracle v2 - Memory Bank

## Overview

This memory bank contains the complete context and current state of the **Product Oracle v2** project - a sophisticated multi-agent investigation system for product managers. After every memory reset, this documentation serves as the comprehensive knowledge base for continuing development work.

## Memory Bank Structure

The memory bank follows a hierarchical structure where each file builds upon previous context:

```
memory-bank/
├── README.md                 # This file - memory bank guide
├── projectbrief.md          # Foundation document (read first)
├── productContext.md        # Product vision and user context
├── systemPatterns.md        # Technical architecture and patterns
├── techContext.md           # Technology stack and development setup
├── activeContext.md         # Current development focus and decisions
└── progress.md              # Implementation status and next steps
```

## File Dependencies and Reading Order

### 1. Start Here: `projectbrief.md`
**Purpose**: Foundation document that shapes all other files
**Content**: Core problem statement, solution architecture, requirements, success criteria
**When to Read**: Always read first - defines project scope and goals

### 2. Product Context: `productContext.md` 
**Purpose**: Why this product exists and who it serves
**Content**: User personas, problem analysis, value proposition, competitive differentiation
**Dependencies**: Built on projectbrief.md requirements
**When to Read**: When understanding user needs or product decisions

### 3. Technical Foundation: `systemPatterns.md`
**Purpose**: System architecture and implementation patterns
**Content**: LangGraph architecture, state management, agent coordination, deployment patterns
**Dependencies**: Assumes projectbrief.md context
**When to Read**: When implementing or modifying system architecture

### 4. Technology Context: `techContext.md`
**Purpose**: Technology stack, dependencies, and development setup
**Content**: Dependencies, MCP architecture, environment setup, deployment configuration
**Dependencies**: Built on systemPatterns.md architecture
**When to Read**: When setting up development environment or adding dependencies

### 5. Current Focus: `activeContext.md`
**Purpose**: Current work focus and recent decisions
**Content**: Development status, architectural decisions, priorities, technical challenges
**Dependencies**: Synthesizes information from all above files
**When to Read**: When starting new work or understanding current direction

### 6. Progress Tracking: `progress.md`
**Purpose**: Implementation status and project evolution
**Content**: What works, what's left to build, known issues, decision evolution
**Dependencies**: References all other files for status assessment
**When to Read**: When assessing project status or planning next steps

## How to Use This Memory Bank

### For New Development Sessions
1. **Always start** by reading `projectbrief.md` to understand the core mission
2. **Review** `activeContext.md` to understand current priorities and recent decisions
3. **Check** `progress.md` to see what's implemented vs what needs work
4. **Reference** technical files (`systemPatterns.md`, `techContext.md`) as needed for implementation

### For Specific Tasks

#### Architecture and Design Work
- Primary: `systemPatterns.md` for architectural patterns
- Secondary: `techContext.md` for technology constraints
- Reference: `projectbrief.md` for requirements validation

#### Implementation Work
- Primary: `activeContext.md` for current priorities and decisions
- Secondary: `progress.md` for current system status
- Reference: `techContext.md` for technical setup and dependencies

#### Product and User Experience Work  
- Primary: `productContext.md` for user needs and product vision
- Secondary: `projectbrief.md` for requirements and success criteria
- Reference: `activeContext.md` for current UX decisions

#### Project Planning and Prioritization
- Primary: `progress.md` for current status and next milestones
- Secondary: `activeContext.md` for current priorities and challenges
- Reference: `projectbrief.md` for overall project scope and timeline

### Updating the Memory Bank

#### When to Update
- **Major implementation milestones**: Update `progress.md` and `activeContext.md`
- **Architectural decisions**: Update `systemPatterns.md` and `activeContext.md`
- **Scope or requirement changes**: Update `projectbrief.md` and dependent files
- **Technology stack changes**: Update `techContext.md`
- **User research or product insights**: Update `productContext.md`

#### How to Update
1. **Update the specific content** in the relevant file
2. **Cross-reference dependencies** - ensure other files remain consistent
3. **Update activeContext.md** to reflect the current state after changes
4. **Update progress.md** if implementation status changed

## Key Project Information (Quick Reference)

### Current Status (January 2025)
- **Phase**: Foundation complete, entering Phase 2A implementation
- **Architecture**: LangGraph-based multi-agent orchestration with 4-phase workflow
- **Technology**: Python 3.13+, LangGraph, LangChain, MCP servers for external integration
- **Priority**: MCP server implementations for HubSpot, Slack, Jira, Pendo

### Core Architecture
```
User Query → Brainstorm → Supervisor → Report → Approval
                ↑                               ↓
                └──── Revision Loop (if needed) ─┘
```

### Four Specialized Agents
- **HubSpot Agent**: CRM data and customer insights
- **Slack Agent**: Internal communication analysis
- **Jira Agent**: Project management and development workflow  
- **Pendo Agent**: Product analytics and user behavior

### Technical Patterns
- **State Management**: Pydantic schemas with LangGraph state orchestration
- **Human-in-the-Loop**: Modern interrupt() pattern for approval workflows
- **Memory Management**: LangMem RunningSummary for context compression
- **External Integration**: MCP servers for standardized API access
- **Structured Outputs**: Pydantic models for all LLM interactions

### Development Environment
```bash
# Quick setup
uv venv && uv pip install -e .
cp .env.example .env  # Add API keys
python src/main.py    # Run with placeholders
```

## Critical Success Factors

### Immediate Priorities (Next 2-3 weeks)
1. **HubSpot MCP server implementation** - enables first working agent
2. **Brainstorm subgraph completion** - enables investigation planning workflow  
3. **Basic agent-MCP integration** - proves external data access concept
4. **End-to-end workflow testing** - validates architectural decisions

### Quality Standards
- **Type Safety**: 100% type hints on all public interfaces
- **Structured Outputs**: All LLM interactions use Pydantic models
- **Error Handling**: Graceful degradation with fallback behaviors
- **Human Oversight**: Approval points at critical workflow stages
- **Memory Management**: Context preservation across long investigations

### Success Metrics
- **Investigation completeness**: 90%+ of queries result in actionable insights
- **Time efficiency**: 70% reduction vs manual investigation time
- **User satisfaction**: >85% PM approval rating for generated reports
- **System reliability**: <5% failure rate in agent executions

## Memory Bank Maintenance

This memory bank should be **updated after each major development session** to maintain accuracy for future memory resets. The memory bank is the **only persistent knowledge** between sessions, making its accuracy critical for project continuity.

**Remember**: After every memory reset, this memory bank is the complete source of truth for continuing Product Oracle v2 development. Read the files in order, understand the current context, and build upon the established architectural foundation.

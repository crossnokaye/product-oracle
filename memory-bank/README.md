# Product Oracle v2 Memory Bank

## Overview

This Memory Bank serves as the **comprehensive knowledge repository** for Product Oracle v2, an AI-powered multi-agent investigation system for product managers. The Memory Bank captures all essential project context, technical decisions, and development progress to enable effective continuation of work across development sessions.

## Memory Bank Philosophy

Since AI systems have ephemeral memory that resets between sessions, this Memory Bank serves as the **persistent knowledge foundation** that enables:

- **Context Continuity**: Complete project understanding across development sessions
- **Decision History**: Comprehensive record of architectural choices and rationale  
- **Progress Tracking**: Clear visibility into what's complete and what's next
- **Knowledge Transfer**: Effective handoffs between developers and AI assistants
- **Strategic Alignment**: Consistent development focus on core objectives

## File Structure & Purpose

### Core Memory Bank Files

#### 📋 [`projectbrief.md`](./projectbrief.md) - Foundation Document
**Purpose**: Defines core mission, success criteria, and fundamental architectural decisions
**Key Contents**:
- Strategic vision and objectives
- Supervisor vs Orchestrator architectural choice
- Success metrics and validation criteria
- Risk management and scope boundaries
- Evolution roadmap

**When to Read**: Start of every session, when making architectural decisions

#### 👥 [`productContext.md`](./productContext.md) - User Experience Focus  
**Purpose**: User personas, value propositions, and experience design principles
**Key Contents**:
- Primary PM personas and pain points
- Core value propositions and user journey maps
- Success scenarios and experience principles
- Natural language interaction patterns

**When to Read**: When working on user-facing features, UX design, or Slack bot interface

#### 🏗️ [`systemPatterns.md`](./systemPatterns.md) - Technical Architecture
**Purpose**: LangGraph patterns, implementation approaches, and system design
**Key Contents**:
- LangGraph Supervisor Architecture implementation
- Shared State Schemas pattern
- Multi-agent coordination patterns
- Memory management and human-in-the-loop patterns
- Error handling and resilience strategies

**When to Read**: When implementing new components, debugging architecture issues, or making technical decisions

#### 🛠️ [`techContext.md`](./techContext.md) - Technology Stack
**Purpose**: Technology choices, dependencies, development environment, and deployment
**Key Contents**:
- LangGraph framework and key components
- Claude Sonnet 4 integration patterns
- Python development stack (uv, Pydantic, etc.)
- MCP server architecture and external integrations
- Development workflow and deployment considerations

**When to Read**: When setting up development environment, adding dependencies, or deploying

#### 🎯 [`activeContext.md`](./activeContext.md) - Current Development State
**Purpose**: Current work focus, recent achievements, immediate next steps
**Key Contents**:
- Active development priorities and progress
- Recent technical achievements and decisions
- Current challenges and proposed solutions
- Immediate next steps and medium-term goals
- Development insights and preferences

**When to Read**: At the start of every development session to understand current focus

#### 📊 [`progress.md`](./progress.md) - Status & Evolution Tracking
**Purpose**: Implementation status, milestones achieved, and long-term progress
**Key Contents**:
- Overall project completion status (70%)
- Development phase tracking and milestones
- Technical achievements and production readiness
- Performance metrics and validation results
- Risk assessment and long-term roadmap

**When to Read**: For project status updates, milestone planning, and progress reporting

## How to Use the Memory Bank

### 🚀 Starting a New Development Session

1. **Read [`activeContext.md`](./activeContext.md)** - Understand current priorities and recent work
2. **Review [`progress.md`](./progress.md)** - Check overall status and what's been completed
3. **Reference [`systemPatterns.md`](./systemPatterns.md)** - Understand implementation patterns for your task
4. **Check [`techContext.md`](./techContext.md)** - Ensure environment setup and dependencies are current

### 🔧 Working on Specific Features

- **Brainstorm/Report/Approval Subgraphs**: Focus on [`systemPatterns.md`](./systemPatterns.md) for LangGraph patterns
- **Agent Development**: Review [`techContext.md`](./techContext.md) for MCP integration patterns
- **User Interface Work**: Study [`productContext.md`](./productContext.md) for UX principles and user journeys
- **Architectural Decisions**: Consult [`projectbrief.md`](./projectbrief.md) for strategic alignment

### 📝 Updating the Memory Bank

Memory Bank files should be updated when:

1. **Major milestones completed** - Update [`progress.md`](./progress.md) and [`activeContext.md`](./activeContext.md)
2. **Architectural decisions made** - Update [`systemPatterns.md`](./systemPatterns.md) or [`projectbrief.md`](./projectbrief.md)
3. **Technical approaches change** - Update [`techContext.md`](./techContext.md)
4. **User insights discovered** - Update [`productContext.md`](./productContext.md)
5. **Work priorities shift** - Update [`activeContext.md`](./activeContext.md)

### 🎯 Triggering Memory Bank Updates

Use the phrase **"update memory bank"** when:
- Major development phases complete
- Significant architectural changes made
- New insights about user needs or technical approaches emerge
- Development priorities or timelines shift
- Project scope or success criteria evolve

## Current Project Status Summary

### 📈 Overall Progress: 70% Complete

**Production-Ready Components**:
- ✅ **Core Architecture**: LangGraph Supervisor pattern with shared state schemas
- ✅ **Supervisor Subgraph**: Production-ready with 3 active agents (HubSpot, Slack, Jira)  
- ✅ **Agent Ecosystem**: 3 of 4 agents production-ready with comprehensive MCP integration
- ✅ **Memory Management**: LangMem integration handling enterprise-scale datasets
- ✅ **Infrastructure**: Environment-aware deployment with automatic scaling

**In Development**:
- 🚧 **Pendo Agent**: Analytics integration (75% complete, 25% remaining)
- 🚧 **Brainstorm Subgraph**: Investigation planning interface (75% complete)
- 🚧 **Report Subgraph**: Insight synthesis and recommendations (50% complete)
- 🚧 **Approval Subgraph**: Human validation workflows (25% complete)

**Next Priorities**:
1. Complete Pendo agent for full 4-agent capability
2. Finalize Brainstorm subgraph for collaborative investigation planning  
3. Implement Report subgraph for actionable insight generation

## Key Technical Decisions Captured

### Architecture
- **Supervisor over Orchestrator**: Sequential execution enables deeper cross-data insights
- **Shared State Schemas**: Unified `OverallState` eliminates transformation overhead
- **LangGraph Framework**: Production-ready multi-agent orchestration with human-in-the-loop
- **MCP Integration**: Standardized external API pattern for security and consistency

### Technology Stack
- **LangGraph**: Primary orchestration framework with supervisor patterns
- **Claude Sonnet 4**: Primary LLM with structured output enforcement
- **Python 3.13 + uv**: Modern development stack with fast dependency management
- **Pydantic Models**: Type-safe data validation and structured LLM responses

### Development Philosophy
- **Investigation Quality over Speed**: Prioritize thorough insights over fast execution
- **Human Agency**: Strategic control points rather than full automation
- **Modular Architecture**: Independent component development with clear integration patterns
- **Production-First**: Error handling, graceful degradation, and scalability built-in

---

*This Memory Bank represents the collective knowledge and context for Product Oracle v2 development. It should be referenced regularly and updated as the project evolves to maintain comprehensive context preservation.*

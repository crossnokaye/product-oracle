# Product Oracle v2 - Project Brief

## Project Overview

**Product Oracle v2** is a sophisticated multi-agent investigation system designed to help product managers gather comprehensive insights from multiple data sources through AI-powered orchestration. The system automates the complex process of investigating product questions by intelligently coordinating specialized agents that access different business systems.

## Core Problem Statement

Product managers spend significant time manually gathering insights across disconnected systems (CRM, communication tools, project management, analytics). This leads to:
- Incomplete investigations due to time constraints
- Inconsistent data gathering approaches
- Missing insights from overlooked data sources
- Difficulty synthesizing information from multiple systems

## Solution Architecture

Product Oracle v2 solves this through a **4-phase orchestrated workflow**:

1. **Brainstorm Phase**: Context validation and investigation planning with human approval
2. **Supervisor Phase**: Sequential agent execution with intelligent orchestration
3. **Report Phase**: Structured insight generation and recommendations
4. **Approval Phase**: Human-in-the-loop review with revision capabilities

## Core Requirements

### Functional Requirements
- **Multi-source data gathering**: Integrate HubSpot, Slack, Jira, and Pendo
- **Intelligent orchestration**: Supervisor-driven sequential agent execution
- **Human oversight**: Human-in-the-loop approval and guidance points
- **Comprehensive reporting**: Structured insights with actionable recommendations
- **Revision workflows**: Ability to refine investigations based on feedback

### Technical Requirements
- **LangGraph framework**: State-based workflow orchestration
- **Structured outputs**: Type-safe data handling with Pydantic models
- **Memory management**: Context preservation across workflow phases
- **MCP integration**: External API connectivity through Model Context Protocol
- **State persistence**: Conversation continuity and resumption capability

## Success Criteria

### Primary Metrics
- **Investigation completeness**: 90%+ of queries result in actionable insights
- **Time efficiency**: 70% reduction in manual investigation time
- **Data coverage**: Consistent access to all 4 integrated data sources
- **User satisfaction**: Product manager approval rating >85%

### Secondary Metrics
- **System reliability**: <5% failure rate in agent executions
- **Response time**: Initial investigation plan within 2 minutes
- **Revision efficiency**: <50% of reports require multiple revision cycles

## Scope and Constraints

### In Scope
- Four specialized agents (HubSpot, Slack, Jira, Pendo)
- Sequential agent orchestration with supervisor pattern
- Human approval workflows at key decision points
- Structured report generation with recommendations
- Investigation revision and refinement capabilities

### Out of Scope (V2)
- Real-time data streaming or live dashboards
- Custom agent creation or modification
- Multi-tenant or enterprise user management
- Advanced analytics or ML model training
- Integration beyond the four core data sources

## Key Stakeholders

### Primary Users
- **Product Managers**: Primary users conducting investigations
- **Product Leadership**: Consumers of investigation reports
- **Data Analysts**: Secondary users for data validation

### Technical Stakeholders
- **Development Team**: System implementation and maintenance
- **DevOps Team**: Deployment and infrastructure management
- **Security Team**: Data access and privacy compliance

## Project Timeline and Phases

### Phase 1: Foundation (Current)
- Core architecture implementation
- State schemas and workflow design
- Basic agent structure development
- MCP server scaffolding

### Phase 2: Implementation
- Complete agent implementations
- MCP server integrations
- End-to-end workflow testing
- Human approval workflow implementation

### Phase 3: Refinement
- Performance optimization
- Error handling and recovery
- User experience improvements
- Documentation and training materials

## Risk Assessment

### Technical Risks
- **MCP integration complexity**: External API reliability and authentication
- **Agent coordination**: Proper state management between subgraphs
- **Memory management**: Context size and token limitations

### Business Risks
- **Data quality**: Inconsistent or incomplete external data sources
- **User adoption**: Learning curve for complex investigation workflows
- **Scope creep**: Pressure to add additional data sources or features

## Definition of Done

The Product Oracle v2 system is complete when:
1. All four agents can successfully gather data from their respective sources
2. The supervisor can orchestrate agent execution based on investigation plans
3. Human approval workflows function correctly with revision capabilities
4. Reports are generated with structured insights and recommendations
5. System maintains conversation state and supports resumption
6. Error handling provides graceful degradation and user guidance
7. Documentation enables new users to conduct effective investigations

This project brief serves as the foundational reference for all development decisions and system architecture choices throughout the Product Oracle v2 implementation.

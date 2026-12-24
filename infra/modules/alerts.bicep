// Emails the owner only when the app needs attention. Each alert has an entry in docs/runbook.md.
param location string
param tags object
param ending string
param email string
param siteId string
param workspaceId string
param monthlyBudgetUsd int
param budgetStart string

resource owner 'Microsoft.Insights/actionGroups@2023-01-01' = {
  name: 'ag-dnb-${ending}'
  location: 'global'
  tags: tags
  properties: {
    groupShortName: 'NewsBrief'
    enabled: true
    emailReceivers: [
      {
        name: 'owner'
        emailAddress: email
        useCommonAlertSchema: true
      }
    ]
  }
}

resource unhealthy 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'Daily News Brief - health check failing'
  location: 'global'
  tags: tags
  properties: {
    description: 'The health check has failed for five minutes. See docs/runbook.md.'
    severity: 1
    enabled: true
    scopes: [siteId]
    evaluationFrequency: 'PT1M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          criterionType: 'StaticThresholdCriterion'
          name: 'health'
          metricName: 'HealthCheckStatus'
          metricNamespace: 'Microsoft.Web/sites'
          operator: 'LessThan'
          threshold: 50
          timeAggregation: 'Average'
        }
      ]
    }
    actions: [{ actionGroupId: owner.id }]
  }
}

// The app writes one plain log line for each of these. The alerts only count lines.
var logAlerts = [
  {
    name: 'Daily News Brief - edition is late'
    text: 'An edition is 15 minutes late.'
    query: 'AppTraces | where Message startswith "EDITION_LATE" | summarize lines = count()'
    operator: 'GreaterThan'
    severity: 1
  }
  {
    name: 'Daily News Brief - status check has stopped'
    text: 'The status check has not run for 15 minutes, so outages may be missed.'
    query: 'AppTraces | where Message startswith "STATUS_CHECK_DONE" | summarize lines = count()'
    operator: 'LessThanOrEqual'
    severity: 2
  }
  {
    name: 'Daily News Brief - daily spending limit reached'
    text: 'The app reached its daily spending limit and has started giving things up.'
    query: 'AppTraces | where Message startswith "SPENDING_LIMIT" | summarize lines = count()'
    operator: 'GreaterThan'
    severity: 2
  }
]

resource logRules 'Microsoft.Insights/scheduledQueryRules@2023-12-01' = [
  for alert in logAlerts: {
    name: alert.name
    location: location
    tags: tags
    properties: {
      displayName: alert.name
      description: '${alert.text} See docs/runbook.md.'
      severity: alert.severity
      enabled: true
      scopes: [workspaceId]
      evaluationFrequency: 'PT15M'
      windowSize: 'PT15M'
      skipQueryValidation: true
      autoMitigate: true
      criteria: {
        allOf: [
          {
            query: alert.query
            timeAggregation: 'Total'
            metricMeasureColumn: 'lines'
            operator: alert.operator
            threshold: 0
            failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
          }
        ]
      }
      actions: { actionGroups: [owner.id] }
    }
  }
]

resource budget 'Microsoft.Consumption/budgets@2023-11-01' = {
  name: 'daily-news-brief'
  properties: {
    category: 'Cost'
    amount: monthlyBudgetUsd
    timeGrain: 'Monthly'
    timePeriod: { startDate: budgetStart }
    notifications: {
      half: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 50
        contactEmails: [email]
      }
      most: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 80
        contactEmails: [email]
      }
      all: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 100
        contactEmails: [email]
      }
    }
  }
}

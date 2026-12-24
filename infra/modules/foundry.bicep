// One Foundry resource and one project. Models come from config/models.yaml, so swapping
// a model never needs a change here.
param location string
param tags object
param name string
param appInsightsName string
param appPrincipalId string
param githubPrincipalId string
param deployerId string

var models = loadYamlContent('../../config/models.yaml')
var foundryUser = '53ca6127-db72-4b80-b1b0-d745d6d5456d'
var metricsPublisher = '3913510d-42f4-4e42-8a64-420c390055eb'

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: name
  location: location
  tags: tags
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    allowProjectManagement: true
    customSubDomainName: name
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: account
  name: 'daily-news-brief'
  location: location
  tags: tags
  identity: { type: 'SystemAssigned' }
  properties: {
    displayName: 'Daily News Brief'
    description: 'Agents that find, write, check and answer questions about the news.'
  }
}

// News covers wars, crime and attacks, so only the most severe content is blocked.
// Hidden instructions in prompts and in documents are always blocked.
var harms = ['Hate', 'Sexual', 'Violence', 'Selfharm']

// The Foundry resource takes one change at a time, so each step waits for the one before.
resource guard 'Microsoft.CognitiveServices/accounts/raiPolicies@2025-06-01' = {
  parent: account
  name: 'news-guard'
  dependsOn: [project]
  properties: {
    basePolicyName: 'Microsoft.Default'
    mode: 'Blocking'
    contentFilters: concat(
      map(harms, harm => { name: harm, source: 'Prompt', enabled: true, blocking: true, severityThreshold: 'High' }),
      map(harms, harm => { name: harm, source: 'Completion', enabled: true, blocking: true, severityThreshold: 'High' }),
      [
        { name: 'Jailbreak', source: 'Prompt', enabled: true, blocking: true }
        { name: 'Indirect Attack', source: 'Prompt', enabled: true, blocking: true }
        { name: 'Protected Material Text', source: 'Completion', enabled: true, blocking: true }
        { name: 'Protected Material Code', source: 'Completion', enabled: true, blocking: false }
      ]
    )
  }
}

@batchSize(1)
resource deployments 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = [
  for item in models.deployments: {
    parent: account
    name: item.name
    sku: {
      name: item.sku
      capacity: item.capacity
    }
    properties: {
      model: {
        format: item.format
        name: item.model
        version: item.version
      }
      versionUpgradeOption: 'NoAutoUpgrade'
      raiPolicyName: item.guard ? guard.name : null
    }
  }
]

resource appInsights 'Microsoft.Insights/components@2020-02-02' existing = {
  name: appInsightsName
}

// Lets the Foundry portal show each agent run, next to the app's own traces.
resource tracing 'Microsoft.CognitiveServices/accounts/projects/connections@2025-06-01' = {
  parent: project
  name: 'app-insights'
  dependsOn: [deployments]
  properties: {
    category: 'AppInsights'
    target: appInsights.id
    #disable-next-line BCP036
    authType: 'ProjectManagedIdentity'
    isSharedToAll: false
    metadata: {
      ApiType: 'Azure'
      ResourceId: appInsights.id
      ApplicationInsightsConnectionString: appInsights.properties.ConnectionString
    }
  }
}

resource projectCanTrace 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: appInsights
  name: guid(appInsights.id, 'foundry-project', metricsPublisher)
  properties: {
    principalId: project.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', metricsPublisher)
  }
}

resource appRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: account
  name: guid(account.id, 'app', foundryUser)
  properties: {
    principalId: appPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', foundryUser)
  }
}

// The pipeline publishes agent versions.
resource githubRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(githubPrincipalId)) {
  scope: account
  name: guid(account.id, 'github', foundryUser)
  properties: {
    principalId: githubPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', foundryUser)
  }
}

resource deployerRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(deployerId)) {
  scope: account
  name: guid(account.id, 'deployer', deployerId, foundryUser)
  properties: {
    principalId: deployerId
    principalType: 'User'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', foundryUser)
  }
}

output endpoint string = 'https://${account.name}.cognitiveservices.azure.com'
output projectEndpoint string = 'https://${account.name}.services.ai.azure.com/api/projects/${project.name}'

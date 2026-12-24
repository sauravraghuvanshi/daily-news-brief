// Everything the app needs, in one resource group.
// Only the app registration lives outside it, in the tenant (see modules/signin.bicep).
targetScope = 'resourceGroup'

@description('Name of the azd environment. Used in tags and in the ending of resource names.')
param environmentName string

@description('Region for everything except the Foundry resource.')
param location string = resourceGroup().location

@description('Region for the Foundry resource. Scripts/preflight.py picks one where every model and voice works.')
param aiLocation string = 'swedencentral'

@description('Object ID of whoever is deploying. azd fills this in.')
param deployerId string = ''

@description('A person and a pipeline are different kinds of identity, and role assignments need to know which.')
@allowed(['User', 'ServicePrincipal'])
param deployerType string = 'User'

@description('Object ID of the reader whose votes and settings count.')
param ownerObjectId string = ''

@description('Where to send budget and health alerts.')
param alertEmail string = ''

@description('Client ID of an existing app registration. Leave empty the first time, so one is created.')
param authClientId string = ''

@description('Some tenants need a service management reference on every app registration. Leave empty if yours does not.')
param serviceManagementReference string = ''

@description('Reach Storage and Key Vault through private endpoints. Needed where a policy turns off public access.')
param usePrivateNetwork bool = false

@description('Is Microsoft Defender for Cloud on for this subscription? scripts/preflight.py finds out, so the app shows its cost.')
param defenderForCloud bool = false

@description('Subject claim of the GitHub repo that may deploy. scripts/connect_github.py works it out.')
param githubSubject string = ''

param monthlyBudgetUsd int = 75

@description('First day of the current month. Budgets need a start date.')
param budgetStart string = utcNow('yyyy-MM-01')

var ending = take(uniqueString(subscription().id, resourceGroup().id, environmentName), 6)
var tags = {
  app: 'daily-news-brief'
  'azd-env-name': environmentName
}
var siteName = 'app-daily-news-brief-${ending}'
var siteUrl = 'https://${siteName}.azurewebsites.net'

module monitoring 'modules/monitoring.bicep' = {
  name: 'monitoring'
  params: {
    location: location
    tags: tags
    ending: ending
  }
}

module identities 'modules/identities.bicep' = {
  name: 'identities'
  params: {
    location: location
    tags: tags
    ending: ending
    githubSubject: githubSubject
    assignGithubRoles: deployerType == 'User'
  }
}

module signin 'modules/signin.bicep' = if (empty(authClientId)) {
  name: 'signin'
  params: {
    uniqueName: 'daily-news-brief-${ending}'
    redirectUri: '${siteUrl}/.auth/login/aad/callback'
    signInIdentityPrincipalId: identities.outputs.signInPrincipalId
    serviceManagementReference: serviceManagementReference
  }
}

module storage 'modules/storage.bicep' = {
  name: 'storage'
  params: {
    location: location
    tags: tags
    name: 'stdnb${ending}'
    publicAccess: !usePrivateNetwork
    appPrincipalId: identities.outputs.appPrincipalId
    deployerId: deployerType == 'User' ? deployerId : ''
  }
}

module vault 'modules/keyvault.bicep' = {
  name: 'keyvault'
  params: {
    location: location
    tags: tags
    name: 'kv-dnb-${ending}'
    publicAccess: !usePrivateNetwork
    appPrincipalId: identities.outputs.appPrincipalId
    deployerId: deployerType == 'User' ? deployerId : ''
  }
}

module foundry 'modules/foundry.bicep' = {
  name: 'foundry'
  params: {
    location: aiLocation
    tags: tags
    name: 'ai-daily-news-brief-${ending}'
    appPrincipalId: identities.outputs.appPrincipalId
    githubPrincipalId: deployerType == 'User' ? identities.outputs.githubPrincipalId : ''
    deployerId: deployerType == 'User' ? deployerId : ''
  }
}

module network 'modules/network.bicep' = if (usePrivateNetwork) {
  name: 'network'
  params: {
    location: location
    tags: tags
    ending: ending
    storageId: storage.outputs.id
    vaultId: vault.outputs.id
  }
}

module web 'modules/web.bicep' = {
  name: 'web'
  params: {
    location: location
    tags: tags
    ending: ending
    siteName: siteName
    siteUrl: siteUrl
    subnetId: usePrivateNetwork ? network!.outputs.appSubnetId : ''
    appIdentityId: identities.outputs.appIdentityId
    appClientId: identities.outputs.appClientId
    appPrincipalId: identities.outputs.appPrincipalId
    signInIdentityId: identities.outputs.signInIdentityId
    signInClientId: identities.outputs.signInClientId
    authClientId: empty(authClientId) ? signin!.outputs.clientId : authClientId
    authAudience: 'api://${tenant().tenantId}/daily-news-brief-${ending}'
    ownerObjectId: ownerObjectId
    storageName: storage.outputs.name
    vaultName: vault.outputs.name
    foundryEndpoint: foundry.outputs.endpoint
    foundryProjectEndpoint: foundry.outputs.projectEndpoint
    appInsightsName: monitoring.outputs.appInsightsName
    logWorkspaceId: monitoring.outputs.workspaceId
    defenderForCloud: defenderForCloud
  }
}

module alerts 'modules/alerts.bicep' = if (!empty(alertEmail)) {
  name: 'alerts'
  params: {
    location: location
    tags: tags
    ending: ending
    email: alertEmail
    siteId: web.outputs.siteId
    workspaceId: monitoring.outputs.workspaceId
    monthlyBudgetUsd: monthlyBudgetUsd
    budgetStart: budgetStart
  }
}

output AZURE_LOCATION string = location
output AZURE_AI_LOCATION string = aiLocation
output AUTH_CLIENT_ID string = empty(authClientId) ? signin!.outputs.clientId : authClientId
output WEB_APP_NAME string = siteName
output WEB_APP_URL string = siteUrl
output STORAGE_ACCOUNT_NAME string = storage.outputs.name
output KEY_VAULT_NAME string = vault.outputs.name
output FOUNDRY_ENDPOINT string = foundry.outputs.endpoint
output FOUNDRY_PROJECT_ENDPOINT string = foundry.outputs.projectEndpoint
output GITHUB_CLIENT_ID string = identities.outputs.githubClientId

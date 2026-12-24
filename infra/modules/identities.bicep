// Three identities, so each one can do only its own job.
//   app      what the running app uses
//   signin   stands in for a client secret in App Service sign-in. No roles
//   github   what the deployment workflow uses. Rights on this resource group only
param location string
param tags object
param ending string
param githubSubject string

@description('The pipeline must not be able to change its own rights, so only a person assigns them.')
param assignGithubRoles bool

resource app 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-dnb-app-${ending}'
  location: location
  tags: tags
}

resource signIn 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-dnb-signin-${ending}'
  location: location
  tags: tags
}

resource github 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = if (!empty(githubSubject)) {
  name: 'id-dnb-github-${ending}'
  location: location
  tags: tags
}

resource githubTrust 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = if (!empty(githubSubject)) {
  parent: github
  name: 'github-main'
  properties: {
    issuer: 'https://token.actions.githubusercontent.com'
    subject: githubSubject
    audiences: ['api://AzureADTokenExchange']
  }
}

var contributor = 'b24988ac-6180-42a0-ab88-20f7382dd24c'
var rbacAdministrator = 'f58310d9-a9f6-439a-9e8d-f62e7b41a168'

// The only roles the pipeline may hand out or take away.
var grantable = join([
  '53ca6127-db72-4b80-b1b0-d745d6d5456d' // Foundry User
  'ba92f5b4-2d11-453d-a403-e96b0029c9fe' // Storage Blob Data Contributor
  '0a9a7e1f-b9d0-4cc4-a60d-0319b160aaa3' // Storage Table Data Contributor
  '4633458b-17de-408a-b874-0445c86b69e6' // Key Vault Secrets User
  '3913510d-42f4-4e42-8a64-420c390055eb' // Monitoring Metrics Publisher
], ', ')

resource githubContributor 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(githubSubject) && assignGithubRoles) {
  name: guid(resourceGroup().id, 'github', contributor)
  properties: {
    principalId: github!.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', contributor)
  }
}

resource githubRoleAdministrator 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(githubSubject) && assignGithubRoles) {
  name: guid(resourceGroup().id, 'github', rbacAdministrator)
  properties: {
    principalId: github!.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', rbacAdministrator)
    conditionVersion: '2.0'
    condition: '((!(ActionMatches{\'Microsoft.Authorization/roleAssignments/write\'})) OR (@Request[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${grantable}})) AND ((!(ActionMatches{\'Microsoft.Authorization/roleAssignments/delete\'})) OR (@Resource[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${grantable}}))'
  }
}

output appIdentityId string = app.id
output appClientId string = app.properties.clientId
output appPrincipalId string = app.properties.principalId
output signInIdentityId string = signIn.id
output signInClientId string = signIn.properties.clientId
output signInPrincipalId string = signIn.properties.principalId
output githubClientId string = empty(githubSubject) ? '' : github!.properties.clientId
output githubPrincipalId string = empty(githubSubject) ? '' : github!.properties.principalId

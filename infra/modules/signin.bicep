// The app registration for sign-in. It lives in the tenant, not in the resource group.
// main.bicep runs this once. After that, the saved client ID is used and nothing here runs.
extension microsoftGraphV1

param uniqueName string
param redirectUri string
param signInIdentityPrincipalId string
param serviceManagementReference string

var scopeId = guid(uniqueName, 'user_impersonation')

// Lets the owner call their own app with a token from `az account get-access-token`.
// The app still checks that the caller is on the allowed list.
var azureCli = '04b07795-8ddb-461a-bbee-02f9e1bf7b46'

resource registration 'Microsoft.Graph/applications@v1.0' = {
  uniqueName: uniqueName
  displayName: 'Daily News Brief (${uniqueName})'
  signInAudience: 'AzureADMyOrg'
  serviceManagementReference: empty(serviceManagementReference) ? null : serviceManagementReference
  identifierUris: ['api://${tenant().tenantId}/${uniqueName}']
  web: {
    redirectUris: [redirectUri]
    implicitGrantSettings: { enableIdTokenIssuance: true }
  }
  api: {
    requestedAccessTokenVersion: 2
    oauth2PermissionScopes: [
      {
        id: scopeId
        value: 'user_impersonation'
        type: 'User'
        isEnabled: true
        adminConsentDisplayName: 'Use Daily News Brief'
        adminConsentDescription: 'Use Daily News Brief as the signed-in person.'
        userConsentDisplayName: 'Use Daily News Brief'
        userConsentDescription: 'Use Daily News Brief as you.'
      }
    ]
    preAuthorizedApplications: [
      {
        appId: azureCli
        delegatedPermissionIds: [scopeId]
      }
    ]
  }
}

// The sign-in identity proves who the app is, so there is no client secret to store or rotate.
resource trust 'Microsoft.Graph/applications/federatedIdentityCredentials@v1.0' = {
  name: '${registration.uniqueName}/app-service-sign-in'
  issuer: '${environment().authentication.loginEndpoint}${tenant().tenantId}/v2.0'
  subject: signInIdentityPrincipalId
  audiences: ['api://AzureADTokenExchange']
}

resource servicePrincipal 'Microsoft.Graph/servicePrincipals@v1.0' = {
  appId: registration.appId
}

output clientId string = registration.appId

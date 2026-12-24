// The web app: pages, API, scheduler and the private podcast link.
param location string
param tags object
param ending string
param siteName string
param siteUrl string
param subnetId string
param appIdentityId string
param appClientId string
param appPrincipalId string
param signInIdentityId string
param signInClientId string
param authClientId string
param authAudience string
param ownerObjectId string
param storageName string
param vaultName string
param foundryEndpoint string
param foundryProjectEndpoint string
param appInsightsName string
param logWorkspaceId string
param defenderForCloud bool

var azureCli = '04b07795-8ddb-461a-bbee-02f9e1bf7b46'

resource appInsights 'Microsoft.Insights/components@2020-02-02' existing = {
  name: appInsightsName
}

resource plan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: 'plan-dnb-${ending}'
  location: location
  tags: tags
  kind: 'linux'
  sku: { name: 'B1', capacity: 1 }
  properties: { reserved: true }
}

resource site 'Microsoft.Web/sites@2023-12-01' = {
  name: siteName
  location: location
  tags: union(tags, { 'azd-service-name': 'web' })
  kind: 'app,linux'
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${appIdentityId}': {}
      '${signInIdentityId}': {}
    }
  }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    clientAffinityEnabled: false
    virtualNetworkSubnetId: empty(subnetId) ? null : subnetId
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.14'
      appCommandLine: 'python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips "*" --no-access-log'
      alwaysOn: true
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      scmMinTlsVersion: '1.2'
      http20Enabled: true
      healthCheckPath: '/healthz'
    }
  }

  resource settings 'config' = {
    name: 'appsettings'
    properties: {
      APPLICATIONINSIGHTS_CONNECTION_STRING: appInsights.properties.ConnectionString
      APP_BASE_URL: siteUrl
      AZURE_CLIENT_ID: appClientId
      DEFENDER_FOR_CLOUD: defenderForCloud ? 'true' : 'false' // so About this brief shows its cost
      FOUNDRY_ENDPOINT: foundryEndpoint
      FOUNDRY_PROJECT_ENDPOINT: foundryProjectEndpoint
      KEY_VAULT_NAME: vaultName
      OWNER_OBJECT_ID: ownerObjectId
      PRIVATE_NETWORK: empty(subnetId) ? 'false' : 'true' // so About this brief shows the right cost
      STORAGE_ACCOUNT_NAME: storageName
      OVERRIDE_USE_MI_FIC_ASSERTION_CLIENTID: signInClientId
      SCM_DO_BUILD_DURING_DEPLOYMENT: 'true'
      WEBSITES_CONTAINER_START_TIME_LIMIT: '600' // a B1 needs two to three minutes to unpack and start
      WEBSITE_HTTPLOGGING_RETENTION_DAYS: '3'
    }
  }

  // Deployments use identities, never the old user name and password.
  resource noFtpPassword 'basicPublishingCredentialsPolicies' = {
    name: 'ftp'
    properties: { allow: false }
  }
  resource noScmPassword 'basicPublishingCredentialsPolicies' = {
    name: 'scm'
    properties: { allow: false }
  }

  resource signIn 'config' = {
    name: 'authsettingsV2'
    dependsOn: [settings]
    properties: {
      platform: { enabled: true, runtimeVersion: '~1' }
      globalValidation: {
        requireAuthentication: true
        unauthenticatedClientAction: 'RedirectToLoginPage'
        redirectToProvider: 'azureactivedirectory'
        // Podcast apps can't sign in, so that path is protected by its secret link instead.
        excludedPaths: ['/healthz', '/podcast/*']
      }
      identityProviders: {
        azureActiveDirectory: {
          enabled: true
          registration: {
            openIdIssuer: '${environment().authentication.loginEndpoint}${tenant().tenantId}/v2.0'
            clientId: authClientId
            clientSecretSettingName: 'OVERRIDE_USE_MI_FIC_ASSERTION_CLIENTID'
          }
          validation: {
            allowedAudiences: [authClientId, authAudience]
            defaultAuthorizationPolicy: {
              allowedApplications: [authClientId, azureCli]
            }
          }
        }
      }
      login: {
        tokenStore: { enabled: true }
        preserveUrlFragmentsForLogins: true
        // Stay signed in for 30 days at a time.
        cookieExpiration: { convention: 'FixedTime', timeToExpiration: '30.00:00:00' }
      }
      httpSettings: { requireHttps: true }
    }
  }
}

resource appCanTrace 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: appInsights
  name: guid(appInsights.id, 'app', 'metrics-publisher')
  properties: {
    principalId: appPrincipalId
    principalType: 'ServicePrincipal'
    // Monitoring Metrics Publisher
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '3913510d-42f4-4e42-8a64-420c390055eb')
  }
}

resource platformLogs 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  scope: site
  name: 'platform-logs'
  properties: {
    workspaceId: logWorkspaceId
    logs: [
      { category: 'AppServicePlatformLogs', enabled: true }
      { category: 'AppServiceConsoleLogs', enabled: true }
    ]
  }
}

output siteId string = site.id

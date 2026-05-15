import { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button, Card, Typography, Tag, Space, Input, Select, TextArea, Toast, Layout } from '@douyinfe/semi-ui'
import { IconComment } from '@douyinfe/semi-icons'
import { getConfig, saveConfig, getStatus, adminLogin, adminCheck } from '../api'

const { Title, Text, Paragraph } = Typography

export default function Admin() {
  const navigate = useNavigate()
  const [authenticated, setAuthenticated] = useState(false)
  const [checking, setChecking] = useState(true)
  const [token, setToken] = useState(sessionStorage.getItem('admin-token') || '')
  const [saving, setSaving] = useState(false)

  const [loginPw, setLoginPw] = useState('')
  const [loginErr, setLoginErr] = useState('')
  const [loggingIn, setLoggingIn] = useState(false)

  const [form, setForm] = useState({
    provider: 'openai-compatible', baseUrl: '', workspaceSlug: '', apiKey: '',
    maxConcurrency: 5, qdrantUrl: '', embeddingsUrl: '', embeddingModel: '',
    topKPerCollection: 3, systemPrompt: '',
  })
  const [status, setStatus] = useState(null)
  const [newPassword, setNewPassword] = useState('')

  useEffect(() => {
    if (token) {
      adminCheck(token).then(r => {
        if (r.ok) { setAuthenticated(true); loadData() }
        else { sessionStorage.removeItem('admin-token'); setToken('') }
        setChecking(false)
      }).catch(() => setChecking(false))
    } else {
      setChecking(false)
    }
  }, [])

  const loadData = useCallback(async () => {
    try { const c = await getConfig(); setForm(f => ({ ...f, ...c })) } catch {}
    try { setStatus(await getStatus()) } catch {}
  }, [])

  const handleLogin = async () => {
    if (!loginPw.trim()) { setLoginErr('请输入密码'); return }
    setLoggingIn(true); setLoginErr('')
    try {
      const r = await adminLogin(loginPw)
      if (r.ok) {
        sessionStorage.setItem('admin-token', r.token)
        setToken(r.token); setAuthenticated(true); loadData()
      } else {
        setLoginErr(r.error || '密码错误'); setLoginPw('')
      }
    } catch { setLoginErr('网络错误') }
    finally { setLoggingIn(false) }
  }

  const handleLogout = () => {
    sessionStorage.removeItem('admin-token'); setToken(''); setAuthenticated(false)
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      await saveConfig(form)
      Toast.success('配置已保存')
      const c = await getConfig(); setForm(f => ({ ...f, ...c }))
    } catch (e) {
      e.message === 'unauthorized' ? (Toast.error('登录过期'), handleLogout()) : Toast.error('保存失败')
    }
    setSaving(false)
  }

  const handleChangePassword = async () => {
    if (!newPassword.trim() || newPassword.length < 4) { Toast.warning('密码至少4个字符'); return }
    try { await saveConfig({ adminPassword: newPassword.trim() }); Toast.success('密码已修改'); setNewPassword('') }
    catch (e) { e.message === 'unauthorized' ? handleLogout() : Toast.error('修改失败') }
  }

  // Login screen
  if (!authenticated) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh', background: 'var(--semi-color-bg-0)' }}>
        <Card style={{ width: 380 }}>
          <Title heading={3} style={{ textAlign: 'center', marginBottom: 24 }}>后台管理</Title>
          {checking ? (
            <Text type="tertiary" style={{ display: 'block', textAlign: 'center' }}>验证登录状态...</Text>
          ) : (
            <Space vertical style={{ width: '100%' }}>
              <Input mode='password' size='large' placeholder='管理员密码' value={loginPw}
                onChange={setLoginPw} onEnterPress={handleLogin} />
              <Button theme='solid' size='large' block loading={loggingIn} onClick={handleLogin}>
                登录
              </Button>
              {loginErr && <Text type='danger' size='small'>{loginErr}</Text>}
            </Space>
          )}
        </Card>
      </div>
    )
  }

  // Admin dashboard
  const inputProps = (key, placeholder) => ({
    value: String(form[key] || ''),
    onChange: v => setForm(prev => ({ ...prev, [key]: v })),
    placeholder,
  })

  return (
    <Layout style={{ height: '100vh' }}>
      <Layout.Header style={{
        display: 'flex', justifyContent: 'space-between', alignItems: 'center',
        background: '#fff', padding: '0 24px', borderBottom: '1px solid var(--semi-color-border)',
      }}>
        <Title heading={4} style={{ margin: 0 }}>后台管理</Title>
        <Space>
          <Button theme='light' icon={<IconComment />} onClick={() => navigate('/chat')}>咨询</Button>
          <Button type='danger' theme='light' onClick={handleLogout}>退出</Button>
        </Space>
      </Layout.Header>

      <Layout.Content style={{ padding: 24, maxWidth: 900, margin: '0 auto', overflow: 'auto' }}>
        <Space vertical style={{ width: '100%' }} spacing={16}>
          {/* LLM Config */}
          <Card>
            <Title heading={5}>LLM 配置</Title>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px 20px', marginTop: 16 }}>
              <div>
                <Text size='small' type='tertiary'>接入模式</Text>
                <Select value={form.provider} onChange={v => setForm(p => ({ ...p, provider: v }))}
                  optionList={[
                    { label: 'OpenAI Compatible', value: 'openai-compatible' },
                    { label: 'Anthropic Compatible', value: 'anthropic-compatible' },
                    { label: 'AnythingLLM', value: 'anythingllm' },
                  ]} style={{ width: '100%', marginTop: 4 }} />
              </div>
              <div>
                <Text size='small' type='tertiary'>模型</Text>
                <Input {...inputProps('workspaceSlug', 'gpt-4o')} style={{ marginTop: 4 }} />
              </div>
              <div>
                <Text size='small' type='tertiary'>Base URL</Text>
                <Input {...inputProps('baseUrl', 'https://api.openai.com/v1')} style={{ marginTop: 4 }} />
              </div>
              <div>
                <Text size='small' type='tertiary'>API Key</Text>
                <Input mode='password' {...inputProps('apiKey', 'sk-...')} style={{ marginTop: 4 }} />
              </div>
              <div>
                <Text size='small' type='tertiary'>Qdrant URL</Text>
                <Input {...inputProps('qdrantUrl', 'http://127.0.0.1:6333')} style={{ marginTop: 4 }} />
              </div>
              <div>
                <Text size='small' type='tertiary'>Embeddings URL</Text>
                <Input {...inputProps('embeddingsUrl', 'http://127.0.0.1:1234/v1/embeddings')} style={{ marginTop: 4 }} />
              </div>
              <div>
                <Text size='small' type='tertiary'>Embedding 模型</Text>
                <Input {...inputProps('embeddingModel', 'text-embedding-qwen3-embedding-4b')} style={{ marginTop: 4 }} />
              </div>
              <div>
                <Text size='small' type='tertiary'>TopK / Collection</Text>
                <Input type='number' {...inputProps('topKPerCollection', '3')} style={{ marginTop: 4 }} />
              </div>
            </div>
          </Card>

          {/* System Prompt */}
          <Card>
            <Title heading={5}>系统提示词</Title>
            <TextArea value={form.systemPrompt} onChange={v => setForm(p => ({ ...p, systemPrompt: v }))}
              rows={12} placeholder='修改后端系统提示词...' style={{ marginTop: 12 }} />
          </Card>

          {/* Concurrency + Password */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
            <Card>
              <Title heading={5}>并发控制</Title>
              <div style={{ marginTop: 12 }}>
                <Text size='small' type='tertiary'>最大并发数</Text>
                <Input type='number' min={1} max={100}
                  value={String(form.maxConcurrency)}
                  onChange={v => setForm(p => ({ ...p, maxConcurrency: Number(v) }))}
                  style={{ marginTop: 4 }} />
              </div>
              <Button theme='solid' block loading={saving} onClick={handleSave} style={{ marginTop: 16 }}>
                保存配置
              </Button>
            </Card>

            <Card>
              <Title heading={5}>修改密码</Title>
              <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
                <Input mode='password' placeholder='新密码' value={newPassword} onChange={setNewPassword} style={{ flex: 1 }} />
                <Button onClick={handleChangePassword}>修改</Button>
              </div>
              <Text type='tertiary' size='small' style={{ display: 'block', marginTop: 12 }}>
                默认密码 admin123，修改后立即生效
              </Text>
            </Card>
          </div>

          {/* Status */}
          <Card>
            <Title heading={5}>运行状态</Title>
            <Space wrap style={{ marginTop: 12 }}>
              {[
                `接口：${form.provider || '--'}`,
                `模型：${form.workspaceSlug || '未配置'}`,
                `并发上限：${form.maxConcurrency || '--'}`,
                `活动请求：${status?.activeRequests ?? '--'}`,
                `TopK：${form.topKPerCollection || '--'}`,
                `Qdrant：${form.qdrantUrl || '未配置'}`,
                `Embeddings：${form.embeddingModel || '未配置'}`,
                `提示词长度：${(form.systemPrompt || '').length}`,
              ].map((t, i) => <Tag key={i} color='grey' size='small'>{t}</Tag>)}
            </Space>
          </Card>
        </Space>
      </Layout.Content>
    </Layout>
  )
}

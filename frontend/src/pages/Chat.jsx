import { useState, useEffect, useRef, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button, TextArea, Tag, Typography, Space, Progress, Empty, Layout, Spin } from '@douyinfe/semi-ui'
import { IconSend, IconSetting } from '@douyinfe/semi-icons'
import { sendMessage } from '../api'

const { Title, Text, Paragraph } = Typography

const routeLabels = {
  major_consult: '专业分析',
  school_consult: '院校对比',
  policy_consult: '政策规则',
  score_tendency: '分数与录取倾向',
  family_emotion: '家庭约束与情绪支持',
}

const quickPrompts = [
  { label: '北邮计算机', text: '北京邮电大学的计算机怎么样？' },
  { label: '临床vs计算机', text: '临床医学和计算机哪个更适合普通家庭？' },
  { label: '山东640分', text: '山东考生，物化生，640分，能不能上山大？' },
  { label: '普通家庭', text: '家里条件一般，想去体制内，学什么专业比较稳？' },
  { label: '提前批', text: '什么是提前批？要不要报？' },
]

export default function Chat() {
  const navigate = useNavigate()
  const [messages, setMessages] = useState([])
  const [prompt, setPrompt] = useState('')
  const [loading, setLoading] = useState(false)
  const [queueVisible, setQueueVisible] = useState(false)
  const [queuePercent, setQueuePercent] = useState(0)
  const streamRef = useRef(null)

  useEffect(() => {
    if (streamRef.current) {
      streamRef.current.scrollTop = streamRef.current.scrollHeight
    }
  }, [messages])

  const handleSend = useCallback(async () => {
    const text = prompt.trim()
    if (!text || loading) return

    setMessages(prev => [...prev, { role: 'user', content: text }])
    setPrompt('')
    setLoading(true)
    setMessages(prev => [...prev, { role: 'assistant', loading: true }])

    try {
      let attempt = 0
      let result
      while (attempt < 20) {
        attempt++
        try {
          result = await sendMessage(text)
          setQueueVisible(false)
          setQueuePercent(0)
          break
        } catch (e) {
          if (e.message === '429') {
            setQueueVisible(true)
            setQueuePercent(Math.min(attempt * 8, 95))
            await new Promise(r => setTimeout(r, 2400))
            continue
          }
          throw e
        }
      }
      if (!result) throw new Error('排队超时')

      setMessages(prev => {
        const updated = [...prev]
        updated[updated.length - 1] = {
          role: 'assistant',
          content: result.answer,
          route: result.route,
          sources: result.sources || [],
        }
        return updated
      })
    } catch (e) {
      setMessages(prev => {
        const updated = [...prev]
        updated[updated.length - 1] = {
          role: 'assistant',
          content: e.message || '请求失败，请稍后重试',
        }
        return updated
      })
    } finally {
      setLoading(false)
      setQueueVisible(false)
    }
  }, [prompt, loading])

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <Layout style={{ height: '100vh' }}>
      <Layout.Header style={{
        display: 'flex', justifyContent: 'space-between', alignItems: 'center',
        background: '#fff', padding: '0 24px', borderBottom: '1px solid var(--semi-color-border)',
      }}>
        <Title heading={4} style={{ margin: 0 }}>AI-gaokao 高考志愿咨询</Title>
        <Button theme='light' icon={<IconSetting />} onClick={() => navigate('/admin')}>后台</Button>
      </Layout.Header>

      <Layout.Content style={{ display: 'flex', flexDirection: 'column', maxWidth: 860, margin: '0 auto', width: '100%', padding: 24, height: 'calc(100vh - 56px)' }}>
        {/* Messages */}
        <div ref={streamRef} style={{
          flex: 1, overflow: 'auto', marginBottom: 16,
          background: 'var(--semi-color-fill-0)', borderRadius: 8, padding: 16,
        }}>
          {messages.length === 0 && (
            <Empty description="输入问题开始咨询，例如：江苏考生，物化地，620分，想学电子信息" />
          )}
          {messages.map((msg, i) => (
            <div key={i} style={{
              marginBottom: 12,
              maxWidth: '82%',
              marginLeft: msg.role === 'user' ? 'auto' : 0,
            }}>
              {msg.loading ? (
                <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '16px 20px' }}>
                  <Spin size="small" />
                  <Text type="tertiary">正在思考...</Text>
                </div>
              ) : (
                <div style={{
                  padding: '14px 20px', borderRadius: 8,
                  background: msg.role === 'user'
                    ? 'var(--semi-color-primary-light-default)'
                    : '#fff',
                  border: msg.role === 'user'
                    ? '1px solid var(--semi-color-primary-light-hover)'
                    : '1px solid var(--semi-color-border)',
                }}>
                  <Text size="small" style={{
                    color: msg.role === 'user'
                      ? 'var(--semi-color-primary)'
                      : 'var(--semi-color-text-2)',
                    marginBottom: 6, display: 'block',
                  }}>
                    {msg.role === 'user' ? '你' : 'AI'}
                  </Text>
                  {msg.content?.split('\n\n').filter(Boolean).map((para, j) => (
                    <Paragraph key={j} style={{ margin: '6px 0', whiteSpace: 'pre-line' }}>
                      {para}
                    </Paragraph>
                  ))}
                  {msg.route && (
                    <Space style={{ marginTop: 10 }}>
                      <Tag size='small' color='blue'>{routeLabels[msg.route] || msg.route}</Tag>
                      {msg.sources?.slice(0, 3).map((s, j) => (
                        <Tag key={j} size='small' color='grey'>{s.split('/').pop()?.replace('.md', '')}</Tag>
                      ))}
                    </Space>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>

        {/* Queue indicator */}
        {queueVisible && (
          <div style={{ marginBottom: 12 }}>
            <Progress percent={queuePercent} size="small" />
            <Text type="tertiary" size="small">排队中，前方请求拥堵，自动重试...</Text>
          </div>
        )}

        {/* Input area */}
        <div style={{
          display: 'flex', alignItems: 'flex-end', gap: 10,
          border: '1px solid var(--semi-color-border)', borderRadius: 8, padding: '8px 12px',
        }}>
          <TextArea
            value={prompt}
            onChange={setPrompt}
            onKeyDown={handleKeyDown}
            rows={3}
            placeholder="描述你的情况：省份、选科、分数/位次、目标方向..."
            style={{ flex: 1, border: 'none', resize: 'none' }}
          />
          <Button
            theme='solid'
            icon={<IconSend />}
            onClick={handleSend}
            disabled={loading || !prompt.trim()}
            style={{ flexShrink: 0 }}
          />
        </div>

        {/* Quick prompts */}
        <Space wrap style={{ marginTop: 10 }}>
          {quickPrompts.map((qp, i) => (
            <Tag key={i} color='grey' size='small' style={{ cursor: 'pointer' }}
              onClick={() => setPrompt(qp.text)}>
              {qp.label}
            </Tag>
          ))}
        </Space>
      </Layout.Content>
    </Layout>
  )
}

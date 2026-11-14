import { useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  ArrowRight, BookOpenCheck, CheckCircle2, ChevronDown,
  ChevronRight, CircleHelp, ClipboardCheck, Compass, LockKeyhole,
  Network, RefreshCcw, Route as RouteIcon,
} from 'lucide-react'
import { Button, Notice, Page, PageHeader } from '../../ui'
import { usePageChrome } from '../../app/shell/shellStore'
import { getApiErrorMessage } from '../../services/apiClient'
import {
  getLearningRoadmap, type LearningRoadmap, type RoadmapChoice,
  type RoadmapNode, type RoadmapStatus,
} from '../../services/learningRoadmapApi'
import { tr } from '../../i18n'
import s from './roadmap.module.css'
import { RoadmapSetupPanel } from './RoadmapSetupPanel'
import { AdaptivePlanPanel } from './AdaptivePlanPanel'

const STATE_ICON: Record<RoadmapStatus, typeof CircleHelp> = {
  needs_diagnosis: CircleHelp,
  not_started: Compass,
  learning: BookOpenCheck,
  needs_validation: ClipboardCheck,
  mastered: CheckCircle2,
}
const SOURCE_CATEGORY: Record<string, string> = {
  direct: '直接练习', indirect: '间接行为', manual: '用户自述', legacy: '历史数据',
}

function isChoice(value: string | null): value is RoadmapChoice {
  return value === 'auto' || value === 'ai_application' ||
    value === 'english' || value === 'general' || /^goal:[1-9]\d*$/.test(value ?? '')
}

export function findRoadmapNode(data: LearningRoadmap | undefined, key: string | null): RoadmapNode | undefined {
  const nodes = data?.stages.flatMap(stage => stage.nodes) ?? []
  return nodes.find(node => node.key === key) ??
    nodes.find(node => node.key === data?.summary.next_node_key) ??
    nodes[0]
}

function StateTag({ node }: { node: RoadmapNode }) {
  const Icon = STATE_ICON[node.status]
  return (
    <span className={s.stateTag} data-state={node.status}>
      <Icon size={14} aria-hidden="true" />
      {node.status_label}
      {node.review_due && <span className={s.due}>{tr('复习到期')}</span>}
    </span>
  )
}

function NodeDetails({ node, onNavigate }: { node: RoadmapNode; onNavigate: (path: string) => void }) {
  return (
    <section className={s.details} aria-label={tr('节点详情')} key={node.key}>
      <div className={s.detailsTitle}>
        <p className={s.eyebrow}>{tr('知识节点 / 验收')}</p>
        <h2>{node.title}</h2>
        <StateTag node={node}/>
      </div>
      <div className={s.detailsSection}>
        <h3>{tr('为什么学')}</h3>
        <p>{node.why}</p>
      </div>
      <div className={s.detailsSection}>
        <h3>{tr('当前判断依据')}</h3>
        <p>{node.status_reason}</p>
        {node.task_count > 0 && <p className={s.muted}>{tr('关联学习任务')}：{node.task_count}</p>}
      </div>
      <div className={s.detailsSection}>
        <h3>{tr('完成条件')}</h3>
        <p>{node.assessment_criteria}</p>
      </div>
      <div className={s.detailsSection}>
        <h3>{tr('建议先修（不作为硬门槛）')}</h3>
        {node.suggested_prerequisites.length === 0
          ? <p className={s.muted}>{tr('无需预先完成指定节点')}</p>
          : <p className={s.muted}>{node.suggested_prerequisites.join(' · ')}</p>}
        {node.blocked && <p className={s.blocked}>{tr('已确认先修尚无充分证据，建议先补对应知识。')}</p>}
        {node.dependency_warning && <p className={s.blocked}>{tr('检测到先修关系循环，暂不作为硬限制。')}</p>}
        {node.confirmed_prerequisites.length > 0 && (
          <p className={s.muted}>
            <Network size={14} aria-hidden="true" /> {tr('个人知识图谱中有已确认先修')}：{node.confirmed_prerequisites.join(' · ')}
          </p>
        )}
      </div>
      <div className={s.detailsSection}>
        <h3>{tr('五维能力证据')}</h3>
        <div className={s.dimensions}>
          {Object.entries(node.dimensions).map(([key, dimension]) => (
            <div className={s.dimension} key={key}>
              <span>{dimension.label}</span>
              <strong>{dimension.direct_count > 0
                ? tr('有直接证据') + ` · ${dimension.direct_count}`
                : tr('待实测')}</strong>
            </div>
          ))}
        </div>
        <p className={s.smallPrint}>{tr('AI Coding 生成项目不算独立实现；证据不足时不推定掌握度。')}</p>
      </div>
      <div className={s.detailsSection}>
        <h3>{tr('可追溯学习证据')}</h3>
        {node.diagnostic_evidence && (
          <div className={s.diagnosticEvidence}>
            <strong>{tr('摸底回答')}</strong>
            <span>{node.diagnostic_evidence.feedback || tr('已记录摸底回答')}</span>
            <small>{tr('摸底不会单次认证“已掌握”')} · {node.diagnostic_evidence.hint_used ? tr('使用过提示') : tr('未记录提示')}</small>
          </div>
        )}
        {node.evidence.length === 0 ? (
          <div className={s.emptyEvidence}>
            <LockKeyhole size={16} aria-hidden="true" />
            <span>{tr('尚无与该节点准确匹配的个人概念练习证据。')}</span>
          </div>
        ) : (
          <ul className={s.evidenceList}>
            {node.evidence.map(item => (
              <li key={item.id}>
                <strong>{tr(SOURCE_CATEGORY[item.category] || '其他来源')}</strong>
                <span>{item.kind} · {item.source_type}
                  {item.source_id ? ` #${item.source_id}` : ''}
                </span>
                <small>{item.observed_at ? item.observed_at.slice(0, 10) : tr('时间未知')}
                  {' · '}{item.independent && item.hint_free
                    ? tr('记录为独立无提示') : tr('未证明独立无提示')}
                </small>
              </li>
            ))}
          </ul>
        )}
        {node.evidence_counts.direct > node.evidence.length && (
          <p className={s.smallPrint}>{tr('仅展示最近的部分证据，详细记录请到掌握度页面查看。')}</p>
        )}
      </div>
      <div className={s.actions}>
        <Button variant="primary" size="sm" onClick={() => onNavigate(node.action.path)}>
          {tr(node.action.label)} <ArrowRight size={15} aria-hidden="true" />
        </Button>
        <Button variant="secondary" size="sm" onClick={() => onNavigate('/mastery')}>{tr('查看掌握证据')}</Button>
        <Button variant="ghost" size="sm" onClick={() => onNavigate('/graph')}>{tr('查看知识关联')}</Button>
      </div>
    </section>
  )
}

export function RoadmapPage() {
  usePageChrome({ title: '学习路线图' })
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const choice = isChoice(params.get('view')) ? params.get('view') as RoadmapChoice : 'auto'
  const [selected, setSelected] = useState<string | null>(null)
  const [opened, setOpened] = useState<string | null>(null)
  const query = useQuery({
    queryKey: ['learning-roadmap', 'current', choice],
    queryFn: () => getLearningRoadmap(choice),
    retry: false, staleTime: 30_000,
  })
  const data = query.data
  const currentStage = data?.summary.current_stage_key ?? null
  const openStage = opened ?? currentStage
  const activeNode = useMemo(() => findRoadmapNode(data, selected), [data, selected])
  const nextNode = useMemo(
    () => data?.summary.next_node_key
      ? data.stages.flatMap(stage => stage.nodes).find(node => node.key === data.summary.next_node_key)
      : undefined,
    [data],
  )

  const pickChoice = (value: RoadmapChoice) => {
    setParams(value === 'auto' ? {} : { view: value })
    setSelected(null)
    setOpened(null)
  }
  const pickNode = (key: string, stageKey: string) => {
    setSelected(key)
    setOpened(stageKey)
  }
  return (
    <Page width="wide">
      <div className={s.page}>
        <PageHeader
          kicker={<><RouteIcon size={15} aria-hidden="true" /> {tr('个人学习路径')}</>}
          title={tr('学习路线图')}
          lead={tr('方向 → 阶段 → 知识节点 → 验收。先给出有依据的候选路线，再决定要学什么。')}
        />
        {query.isLoading ? (
          <div className={s.loading} role="status">{tr('正在读取目标与学习证据…')}</div>
        ) : query.isError ? (
          <Notice tone="danger" title={tr('学习路线暂时不可用')}>
            <p>{getApiErrorMessage(query.error, '请稍后重试。')}</p>
            <Button size="sm" variant="secondary" onClick={() => void query.refetch()}>
              <RefreshCcw size={14} aria-hidden="true" /> {tr('重新加载')}
            </Button>
          </Notice>
        ) : data ? (
          <>
            <section className={s.headCard} aria-label={tr('当前学习方向与下一步')}>
              <div className={s.headContent}>
                <div className={s.overline}>{tr('当前学习方向')} · {data.confirmed && data.active_version ? tr('已确认路线') + ' v' + data.active_version.version : tr('只读候选')}</div>
                <div className={s.directionLine}>
                  <h2>{data.direction.title}</h2>
                  <label className={s.choiceLabel}>
                    <span>{tr('切换目标或方向')}</span>
                    <select aria-label={tr('切换目标或方向')} value={choice}
                      onChange={event => pickChoice(event.target.value as RoadmapChoice)}>
                      <option value="auto">{tr('按当前目标推荐')}</option>
                      {data.goal_options.map(goal => <option key={goal.id} value={`goal:${goal.id}`}>{goal.title}</option>)}
                      <option value="ai_application">{tr('查看 AI 应用开发试点')}</option>
                      <option value="english">{tr('查看英语学习试点')}</option>
                    </select>
                  </label>
                </div>
                <p className={s.headDescription}>{data.direction.reason}</p>
                <div className={s.setupEntry}>
                  <RoadmapSetupPanel roadmap={data} onConfirmed={() => query.refetch()} />
                  {data.confirmed && data.active_version && (
                    <span>{tr('方向已冻结；新证据只更新节点状态')}</span>
                  )}
                </div>
                <div className={s.statRow} aria-label={tr('学习进度口径')}>
                  <span><strong>{data.summary.mastered}/{data.summary.required_total}</strong> {tr('有充分掌握证据的必修节点')}</span>
                  <span><strong>{data.summary.with_direct_evidence}/{data.summary.required_total}</strong> {tr('有直接练习证据的必修节点')}</span>
                </div>
              </div>
              <div className={s.nextCard}>
                <span className={s.eyebrow}>{tr('推荐下一步')}</span>
                {nextNode ? (
                  <>
                    <strong>{nextNode.title}</strong>
                    <span className={s.muted}>{nextNode.status_label} · {data.stages.find(stage => stage.nodes.some(n => n.key === nextNode.key))?.title}</span>
                    <Button size="sm" variant="primary" onClick={() => {
                      const stage = data.stages.find(item => item.nodes.some(n => n.key === nextNode.key))
                      pickNode(nextNode.key, stage?.key ?? data.stages[0].key)
                    }}>
                      {tr('查看下一节点')} <ArrowRight size={14} aria-hidden="true"/>
                    </Button>
                  </>
                ) : <strong>{tr('当前必修节点都已有充分证据')}</strong>}
              </div>
            </section>

            <p className={s.caution}>{tr('路线状态只从本人现有证据派生；学习时长、自述与 AI Coding 结果不自动证明掌握。')}</p>
            <AdaptivePlanPanel roadmap={data} onTasksChanged={() => query.refetch()} />
            <div className={s.columns}>
              <section className={s.timeline} aria-label={tr('路线阶段与节点')}>
                <div className={s.timelineHeading}>
                  <h2>{tr('阶段路线')}</h2>
                  <span className={s.muted}>{data.stages.length} {tr('个阶段')}</span>
                </div>
                {data.stages.map((stage, index) => {
                  const expanded = openStage === stage.key
                  const stageRequired = stage.nodes.filter(n => n.required)
                  const stageMastered = stageRequired.filter(n => n.status === 'mastered').length
                  return (
                    <section className={s.stage} key={stage.key} data-current={currentStage === stage.key}>
                      <button className={s.stageHeader} type="button" aria-expanded={expanded}
                        aria-controls={`roadmap-stage-${stage.key}`}
                        onClick={() => setOpened(expanded ? 'closed' : stage.key)}>
                        <span className={s.stageNumber}>{String(index).padStart(2, '0')}</span>
                        <span className={s.stageText}>
                          <strong>{stage.title}</strong>
                          <span>{stage.objective}</span>
                        </span>
                        <span className={s.stageCounter}>{stageMastered}/{stageRequired.length}</span>
                        {expanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                      </button>
                      {expanded && (
                        <div className={s.stageBody} id={`roadmap-stage-${stage.key}`}>
                          <p className={s.exit}>{tr('阶段验收')}：{stage.exit_criteria}</p>
                          <div className={s.nodeList}>
                            {stage.nodes.map(node => {
                              const Icon = STATE_ICON[node.status]
                              return (
                                <button type="button" key={node.key}
                                  className={s.nodeButton}
                                  data-state={node.status}
                                  aria-pressed={activeNode?.key === node.key}
                                  onClick={() => pickNode(node.key, stage.key)}>
                                  <span className={s.nodeSymbol}><Icon size={16} aria-hidden="true"/></span>
                                  <span className={s.nodeCopy}>
                                    <strong>{node.title}</strong>
                                    <span>{node.status_label}{node.blocked ? ` · ${tr('先修待补')}` : ''}{node.review_due ? ` · ${tr('复习到期')}` : ''}
                                      {node.evidence_counts.direct > 0 ? ` · ${tr('有直接证据')}` : ''}
                                    </span>
                                  </span>
                                  <ChevronRight size={15} aria-hidden="true"/>
                                </button>
                              )
                            })}
                          </div>
                        </div>
                      )}
                    </section>
                  )
                })}
              </section>
              <div className={s.detailColumn}>
                {activeNode && <NodeDetails node={activeNode} onNavigate={navigate}/>}
              </div>
            </div>
            <footer className={s.footnote}>
              <strong>{tr('当前实现范围')}</strong>
              <p>{tr('这是从已有目标、技能模板和学习证据生成的只读候选路线。路线版本确认、自动建任务、动态重规划与跨场景迁移将在后续阶段实现。')}</p>
              <p>{data.summary.progress_denominator}</p>
              <p>{data.summary.mastered_definition}</p>
            </footer>
          </>
        ) : null}
      </div>
    </Page>
  )
}
